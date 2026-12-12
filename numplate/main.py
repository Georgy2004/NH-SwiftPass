from ultralytics import YOLO
import cv2 as cv

from sort.sort import *
from utils import *
def vdo_pross(video_path):
    print("video_path: ",video_path)
    filename_with_ext = os.path.basename(video_path)      # vd_kxV5AkL.mov
    filename = os.path.splitext(filename_with_ext)[0]  # vd_kxV5AkL

    print(filename)
    try:
        # load models
        print("Loading YOLO models...")
        model = YOLO('yolov8n.pt')
        plate_detector_model = YOLO(r'model/license_plate_detector.pt')
        print("Models loaded successfully")

        mot_tracker = Sort()

        # load video
        cap = cv.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise Exception(f"Error: Could not open video file {video_path}")

        vehicle_ids = [2, 3, 5, 7]
        results = {}

        # read frames
        frame_nmb = 0
        ret = True
        print("Starting video processing...")
        
        while ret:
            ret, frame = cap.read()
            if ret:
                results[frame_nmb] = {}
                # detect vehicles
                vehicles = model(frame)[0]
                vehicles_ = []
                for vehicle in vehicles.boxes.data.tolist():
                    x1, y1, x2, y2, score, class_id = vehicle
                    if int(class_id) in vehicle_ids:
                        vehicles_.append([x1, y1, x2, y2, score])

                # track vehicles
                if len(vehicles_) > 0:
                    tracking_ids = mot_tracker.update(np.asarray(vehicles_))
                else:
                    tracking_ids = np.empty((0, 5))  # Empty array with correct shape

                # detect plates
                plates = plate_detector_model(frame)[0]
                print(f"Processing frame {frame_nmb}")

                # Check if plates are detected
                if plates.boxes is not None and len(plates.boxes.data) > 0:
                    for plate in plates.boxes.data.tolist():
                        x1, y1, x2, y2, score, class_id = plate

                        # map plate -> car
                        x1car, y1car, x2car, y2car, car_id = map_car(plate, tracking_ids)

                        if car_id != -1:
                            # crop plate
                            cropped_plate = frame[int(y1): int(y2), int(x1): int(x2), :]

                            # process plate
                            cropped_plate_gray = cv.cvtColor(cropped_plate, cv.COLOR_BGR2GRAY)
                            _, plate_thresholded = cv.threshold(cropped_plate_gray, 64, 255, cv.THRESH_BINARY_INV)

                            # read the number plate
                            result = read_license_plate(plate_thresholded)
                            if result is not None:
                                license_number, license_number_score = result
                            else:
                                license_number, license_number_score = "-1", "-1"

                            if license_number != -1 and not None:
                                results[frame_nmb][car_id] = {'car': {'bbox': [x1car, y1car, x2car, y2car]},
                                                            'plate': {'bbox': [x1, y1, x2, y2],
                                                                        'text': license_number,
                                                                        'bbox_score': score,
                                                                        'text_score': license_number_score}}
                frame_nmb += 1
            else:
                break

        # Clean up
        cap.release()
        print(f"Video processing completed. Processed {frame_nmb} frames.")
        
        # write results
        output_file = filename + '_test_new1.csv'
        write_csv(results, output_file)
        print(f"Results saved to {output_file}")
        return output_file
        
    except Exception as e:
        print(f"Error during video processing: {e}")
        if 'cap' in locals():
            cap.release()
        raise e
