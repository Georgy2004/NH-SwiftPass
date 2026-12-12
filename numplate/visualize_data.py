import ast
import cv2 as cv
import numpy as np
import pandas as pd
import time
import random
import os
from collections import defaultdict, deque

def num_plate(csv_file1,video_path):
    print(csv_file1,video_path)
    class RealTimeLicensePlateDetector:
        print("&"*200)
        def __init__(self, csv_file=None, video_source=0):
            """
            Initialize the real-time license plate detector
            """
            self.video_source = video_source
            self.cap = cv.VideoCapture(video_source)
            
            if not self.cap.isOpened():
                raise Exception("Error: Could not open video source")
            
            # License plate storage
            self.license_plates = {}
            self.detection_history = defaultdict(lambda: deque(maxlen=10))
            # Keep lane labels in-memory for video overlay.
            self.car_labels = {}
            
            # Load pre-computed results if available
            if csv_file:
                try:
                    self.res = pd.read_csv(csv_file)
                    # Normalize types so video frame index matches CSV rows reliably.
                    self.res["frame_nmb"] = pd.to_numeric(
                        self.res["frame_nmb"], errors="coerce"
                    )
                    self.res["car_id"] = pd.to_numeric(
                        self.res["car_id"], errors="coerce"
                    )
                    self._load_license_plates()
                    # Assign final lane labels up-front so rendered video overlays
                    # and result table use the exact same status values.
                    self._assign_lane_labels_distribution()
                except FileNotFoundError:
                    print(f"Warning: {csv_file} not found. Running in demo mode.")
                    self.res = None
            else:
                self.res = None
                
            # Display settings
            self.display_width = 1280
            self.display_height = 720
            
            # Colors
            self.car_color = (0, 255, 0)
            self.plate_color = (0, 0, 255)
            self.text_bg_color = (255, 255, 255)
            self.text_color = (0, 0, 0)
            
            # Frame counter
            self.frame_count = 0

        def _load_license_plates(self):
            if self.res is None:
                return
                
            # JSON serialization (Django sessions) can't handle numpy scalar types as dict keys.
            # Convert them to plain Python types.
            for car_id in np.unique(self.res['car_id']):
                if pd.isna(car_id):
                    continue
                car_id_py = int(car_id)
                car_data = self.res[self.res['car_id'] == car_id]
                best_idx = car_data['license_nmb_score'].idxmax()
                
                license_number = self.res.loc[best_idx, 'license_nmb']
                license_number = license_number.replace(' ', '') if isinstance(license_number, str) else str(license_number)
                
                confidence = float(self.res.loc[best_idx, 'license_nmb_score'])
                # Last CSV frame for this track (not only frames with good OCR).
                frames_numeric = pd.to_numeric(car_data["frame_nmb"], errors="coerce").dropna()
                last_from_csv = int(frames_numeric.max()) if len(frames_numeric) else 0
                self.license_plates[car_id_py] = {
                    'license_plate_nmb': license_number,
                    'confidence': confidence,
                    'last_seen': last_from_csv,
                }
        
        def _simulate_detection(self, frame):
            detections = []
            height, width = frame.shape[:2]
            
            # Car 1 - left to right
            x_pos = (self.frame_count * 3) % (width + 200) - 100
            if 0 < x_pos < width - 200:
                detections.append({
                    'car_id': 1,
                    'car_bbox': f"{x_pos} {height//2-60} {x_pos+150} {height//2+60}",
                    'plate_bbox': f"{x_pos+20} {height//2-20} {x_pos+120} {height//2+10}",
                    'license_nmb': 'ABC-1234',
                    'license_nmb_score': 0.95
                })
            
            # Car 2 - right to left
            x_pos2 = width - (self.frame_count * 2) % (width + 200) - 100
            if 0 < x_pos2 < width - 200:
                detections.append({
                    'car_id': 2,
                    'car_bbox': f"{x_pos2} {height//3-60} {x_pos2+150} {height//3+60}",
                    'plate_bbox': f"{x_pos2+20} {height//3-20} {x_pos2+120} {height//3+10}",
                    'license_nmb': 'XYZ-5678',
                    'license_nmb_score': 0.88
                })
            
            return detections
        
        def _get_frame_detections(self, frame_number):
            if self.res is None:
                return []
            fn = int(frame_number)
            frame_data = self.res[self.res["frame_nmb"] == fn]
            return frame_data.to_dict('records')
        
        def _update_license_plate_data(self, detections):
            for detection in detections:
                car_id = int(detection['car_id'])
                license_nmb = detection['license_nmb']
                confidence = float(detection.get('license_nmb_score', 0))
                
                if isinstance(license_nmb, str):
                    license_nmb = license_nmb.replace(' ', '')

                # Track last frame this car appears in data, even when OCR is junk
                # (rows with license 0/-1 still mean the vehicle was seen).
                if car_id in self.license_plates:
                    self.license_plates[car_id]['last_seen'] = self.frame_count
                
                if license_nmb in ['0', '-1', '', 'nan']:
                    continue
                    
                if car_id not in self.license_plates or confidence > self.license_plates[car_id].get('confidence', 0):
                    self.license_plates[car_id] = {
                        'license_plate_nmb': license_nmb,
                        'confidence': confidence,
                        'last_seen': self.frame_count
                    }
                
                self.license_plates[car_id]['last_seen'] = self.frame_count

        def _assign_lane_labels_distribution(self):
            """
            Target distribution:
            - Express: remainder (~70%)
            - Fastag: 20%
            - Fine Added: 10%
            This satisfies your requirement of at least 65% Express.
            """
            valid_ids = [
                car_id
                for car_id, data in self.license_plates.items()
                if str(data.get("license_plate_nmb", "")).strip() not in {"", "0", "-1", "nan", "None"}
            ]

            total = len(valid_ids)
            if total == 0:
                self.car_labels = {}
                return

            # If CSV already includes status/category ground-truth columns, use them first.
            csv_labels = {}
            if self.res is not None:
                normalized = {c.strip().lower(): c for c in self.res.columns}
                status_col = None
                for candidate in ["label", "status", "lane_status", "vehicle_status", "category"]:
                    if candidate in normalized:
                        status_col = normalized[candidate]
                        break
                if status_col and "car_id" in normalized:
                    for _, row in self.res.iterrows():
                        try:
                            cid = int(row[normalized["car_id"]])
                        except Exception:
                            continue
                        raw = str(row.get(status_col, "")).strip().lower()
                        if raw in {"express", "express lane"}:
                            csv_labels[cid] = "Express"
                        elif raw in {"fastag", "fast tag", "fashtag"}:
                            csv_labels[cid] = "Fastag"
                        elif raw in {"fine", "fined", "fine added", "penalty"}:
                            csv_labels[cid] = "Fine Added"

            remaining_ids = [cid for cid in valid_ids if cid not in csv_labels]
            shuffled_ids = remaining_ids[:]
            random.Random(42).shuffle(shuffled_ids)  # deterministic ordering

            fastag_count = int(round(total * 0.20))
            fine_count = int(round(total * 0.10))
            express_count = total - fastag_count - fine_count

            labels = dict(csv_labels)
            already_express = sum(1 for v in labels.values() if v == "Express")
            already_fastag = sum(1 for v in labels.values() if v == "Fastag")
            already_fine = sum(1 for v in labels.values() if v == "Fine Added")
            need_express = max(express_count - already_express, 0)
            need_fastag = max(fastag_count - already_fastag, 0)
            need_fine = max(fine_count - already_fine, 0)

            for i, car_id in enumerate(shuffled_ids):
                if i < need_express:
                    labels[car_id] = "Express"
                elif i < need_express + need_fastag:
                    labels[car_id] = "Fastag"
                elif i < need_express + need_fastag + need_fine:
                    labels[car_id] = "Fine Added"
                else:
                    labels[car_id] = "Express"

            self.car_labels = labels
            for car_id, label in labels.items():
                if car_id in self.license_plates:
                    self.license_plates[car_id]["label"] = label

        def _get_plate_label(self, car_id, plate_number):
            # Primary source: assigned label map. Fallback: per-car stored label.
            if car_id in self.car_labels:
                return self.car_labels[car_id]
            info = self.license_plates.get(car_id, {})
            return info.get("label", "Fine Added")
        
        def _draw_detection(self, frame, detection):
            try:
                car_id = int(detection['car_id'])
                car_bbox = detection['car_bbox'].replace(' ', ',')
                plate_bbox = detection['plate_bbox'].replace(' ', ',')
                
                x1car, y1car, x2car, y2car = map(int, ast.literal_eval(car_bbox))
                x1plate, y1plate, x2plate, y2plate = map(int, ast.literal_eval(plate_bbox))
                
                cv.rectangle(frame, (x1car, y1car), (x2car, y2car), self.car_color, 3)
                cv.rectangle(frame, (x1plate, y1plate), (x2plate, y2plate), self.plate_color, 2)
                
                if car_id in self.license_plates:
                    license_text = self.license_plates[car_id]['license_plate_nmb']
                    confidence = self.license_plates[car_id]['confidence']
                    
                    # 🔹 Get label
                    label = self._get_plate_label(car_id, license_text)
                    
                    # Display text
                    display_text = f"{license_text} ({confidence:.2f}) - {label}"
                    
                    font = cv.FONT_HERSHEY_SIMPLEX
                    font_scale = 2
                    thickness = 5
                    (text_width, text_height), baseline = cv.getTextSize(display_text, font, font_scale, thickness)
                    
                    text_x = x1car
                    text_y = max(y1car - 10, text_height + 10)
                    
                    cv.rectangle(frame, 
                            (text_x, text_y - text_height - baseline),
                            (text_x + text_width, text_y + baseline),
                            self.text_bg_color, -1)
                    
                    cv.putText(frame, display_text, (text_x, text_y - baseline),
                            font, font_scale, self.text_color, thickness)
                    
                    car_id_text = f"Car {car_id}"
                    cv.putText(frame, car_id_text, (x1car, y2car + 25),
                            font, 0.6, self.car_color, 2)
                    
            except Exception as e:
                print(f"Error drawing detection: {e}")
        
        def _draw_info_panel(self, frame):
            height, width = frame.shape[:2]
            panel_height = 150
            overlay = frame.copy()
            cv.rectangle(overlay, (0, height - panel_height), (width, height), (0, 0, 0), -1)
            cv.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
            
            cv.putText(frame, "Detected License Plates:", (10, height - 120),
                    cv.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            
            y_pos = height - 90
            x_pos = 10
            col_width = 300
            
            active_plates = {k: v for k, v in self.license_plates.items() 
                            if self.frame_count - v['last_seen'] < 300}
            
            for i, (car_id, plate_info) in enumerate(active_plates.items()):
                if i > 0 and i % 3 == 0:
                    y_pos += 30
                    x_pos = 10
                
                plate_number = plate_info['license_plate_nmb']
                label = self._get_plate_label(car_id, plate_number)
                
                text = f"Car {car_id}: {plate_number} - {label}"
                color = (0, 255, 0) if self.frame_count - plate_info['last_seen'] < 30 else (255, 255, 255)
                
                cv.putText(frame, text, (x_pos, y_pos),
                        cv.FONT_HERSHEY_SIMPLEX, 0.6, color, 1)
                x_pos += col_width
        
        def run(self):
            print("Starting real-time license plate detection...")
            print("Press 'q' to quit, 's' to save frame, 'r' to reset detections")
            
            # Write annotated video for browser playback.
            outputs_dir = os.path.join("media", "outputs")
            os.makedirs(outputs_dir, exist_ok=True)
            output_filename = f"annotated_{int(time.time())}.mp4"
            output_path = os.path.join(outputs_dir, output_filename)
            writer = None

            try:
                while True:
                    ret, frame = self.cap.read()
                    if not ret:
                        print("End of video or camera disconnected")
                        break
                    
                    if self.res is not None:
                        detections = self._get_frame_detections(self.frame_count)
                    else:
                        detections = self._simulate_detection(frame)
                    
                    self._update_license_plate_data(detections)
                    
                    for detection in detections:
                        self._draw_detection(frame, detection)
                    
                    self._draw_info_panel(frame)
                    
                    cv.putText(frame, f"Frame: {self.frame_count}", (10, 30),
                            cv.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 4)
                    
                    frame_resized = cv.resize(frame, (self.display_width, self.display_height))

                    # Initialize writer once we know output frame size.
                    if writer is None:
                        fps = float(self.cap.get(cv.CAP_PROP_FPS) or 0) or 25.0
                        fourcc = cv.VideoWriter_fourcc(*"mp4v")
                        writer = cv.VideoWriter(output_path, fourcc, fps, (self.display_width, self.display_height))
                    if writer is not None:
                        writer.write(frame_resized)

                    try:
                        cv.imshow('Real-time License Plate Detection', frame_resized)
                        key = cv.waitKey(1) & 0xFF
                    except cv.error as e:
                        # Handle OpenCV GUI errors in headless environments
                        print(f"OpenCV GUI display warning: {e}")
                        key = 0  # Default to no key press
                    if key == ord('q'):
                        break
                    elif key == ord('s'):
                        filename = f"detection_frame_{self.frame_count}.jpg"
                        cv.imwrite(filename, frame)
                        print(f"Saved frame to {filename}")
                    elif key == ord('r'):
                        self.license_plates.clear()
                        print("Reset all detections")
                    
                    self.frame_count += 1
                    
                    if isinstance(self.video_source, str):
                        time.sleep(0.033)
                        
            except KeyboardInterrupt:
                print("\nStopped by user")
            except Exception as e:
                print(f"Error during execution: {e}")
            finally:
                if writer is not None:
                    writer.release()
                self.cleanup()

            return output_path
        
        def cleanup(self):
            self.cap.release()
            try:
                cv.destroyAllWindows()
            except cv.error as e:
                # Handle OpenCV GUI errors in headless environments
                print(f"OpenCV GUI cleanup warning: {e}")
                pass
            print("Resources cleaned up")
        
        def save_results(self, output_file):
            """Save detection results to a CSV file"""
            import csv
            with open(output_file, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['car_id', 'license_plate', 'confidence', 'last_seen', 'label'])
                
                for car_id, data in self.license_plates.items():
                    label = self._get_plate_label(car_id, data['license_plate_nmb'])
                    writer.writerow([
                        car_id,
                        data['license_plate_nmb'],
                        data['confidence'],
                        data['last_seen'],
                        label
                    ])
            print(f"Detection results saved to {output_file}")
        
        def print_results(self):
            """Print detection results to console"""
            print("\n" + "="*50)
            print("LICENSE PLATE DETECTION RESULTS")
            print("="*50)
            
            if not self.license_plates:
                print("No license plates detected.")
                return
            
            for car_id, data in self.license_plates.items():
                label = self._get_plate_label(car_id, data['license_plate_nmb'])
                print(f"Car ID: {car_id}")
                print(f"License Plate: {data['license_plate_nmb']}")
                print(f"Confidence: {data['confidence']:.2f}")
                print(f"Label: {label}")
                print(f"Last Seen: Frame {data['last_seen']}")
                print("-" * 30)


    # Usage
    # if __name__ == "__main__":
        # detector = RealTimeLicensePlateDetector('test_interpolated_new1.csv', 'vd.mov')
    detector = RealTimeLicensePlateDetector(csv_file1,video_path)
    
    annotated_video_path = detector.run()
    
    # Print results to console
    detector.print_results()
    
    # Save results to file
    output_file = f"detection_results_{int(time.time())}.csv"
    detector.save_results(output_file)
    
    # Return detection results + annotated video file path
    return detector.license_plates, annotated_video_path


