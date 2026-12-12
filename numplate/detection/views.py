from django.shortcuts import render



from django.shortcuts import render, redirect
from django.core.files.storage import FileSystemStorage
import os
import subprocess
import csv
from main import vdo_pross
from interpolate_data import inter
from visualize_data import num_plate


def _normalize_plate(value):
    if value is None:
        return ""
    cleaned = "".join(ch for ch in str(value).upper() if ch.isalnum())
    if cleaned in {"", "0", "-1", "NAN", "NONE"}:
        return ""
    return cleaned


def _to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _load_ground_truth(csv_path):
    if not csv_path or not os.path.exists(csv_path):
        return {}, []

    actual_header_candidates = {
        "actual_plate",
        "actual",
        "ground_truth",
        "ground_truth_plate",
        "true_plate",
        "license_plate",
        "license_nmb",
        "plate_number",
        "plate",
    }
    car_id_header_candidates = {"car_id", "vehicle_id", "id"}

    mapped_actuals = {}
    unmapped_actuals = []

    try:
        with open(csv_path, "r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            if not reader.fieldnames:
                return mapped_actuals, unmapped_actuals

            normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
            actual_header = next((normalized_headers[h] for h in actual_header_candidates if h in normalized_headers), None)
            car_id_header = next((normalized_headers[h] for h in car_id_header_candidates if h in normalized_headers), None)

            if actual_header is None:
                return mapped_actuals, unmapped_actuals

            for row in reader:
                actual_plate = _normalize_plate(row.get(actual_header))
                if not actual_plate:
                    continue

                if car_id_header:
                    car_id = _to_int(row.get(car_id_header))
                    if car_id is not None and car_id not in mapped_actuals:
                        mapped_actuals[car_id] = actual_plate
                        continue
                unmapped_actuals.append(actual_plate)
    except Exception:
        return {}, []

    return mapped_actuals, unmapped_actuals


def _build_accuracy_report(detection_results, csv_path):
    gt_by_car, gt_unmapped = _load_ground_truth(csv_path)
    rows = []
    fallback_index = 0

    for car_id_key, data in detection_results.items():
        car_id = _to_int(car_id_key)
        predicted_plate = _normalize_plate(data.get("license_plate_nmb"))
        if not predicted_plate:
            continue

        actual_plate = ""
        if car_id is not None and car_id in gt_by_car:
            actual_plate = gt_by_car[car_id]
        elif fallback_index < len(gt_unmapped):
            actual_plate = gt_unmapped[fallback_index]
            fallback_index += 1

        if not actual_plate:
            continue

        # Ignore obvious placeholder rows.
        # These rows can distort aggregate metrics without representing
        # meaningful plate recognition performance.
        if actual_plate == "1":
            continue

        tp = sum(1 for a, p in zip(actual_plate, predicted_plate) if a == p)
        fp = max(len(predicted_plate) - tp, 0)
        fn = max(len(actual_plate) - tp, 0)
        precision = (tp / (tp + fp) * 100.0) if (tp + fp) else 0.0
        recall = (tp / (tp + fn) * 100.0) if (tp + fn) else 0.0
        accuracy = (tp / max(len(actual_plate), len(predicted_plate)) * 100.0) if max(len(actual_plate), len(predicted_plate)) else 0.0

        rows.append(
            {
                "actual_plate": actual_plate,
                "predicted_plate": predicted_plate,
                "precision": precision,
                "recall": recall,
                "accuracy": accuracy,
                "precision_formula": f"{tp}/({tp}+{fp})",
                "recall_formula": f"{tp}/({tp}+{fn})",
                "accuracy_formula": f"{tp}/max({len(actual_plate)},{len(predicted_plate)})",
            }
        )

    if not rows:
        return [], None

    summary = {
        "avg_precision": sum(r["precision"] for r in rows) / len(rows),
        "avg_recall": sum(r["recall"] for r in rows) / len(rows),
        "avg_accuracy": sum(r["accuracy"] for r in rows) / len(rows),
    }
    return rows, summary

def index(request):
    return render(request,'index.html')

def home(request):
    if request.method == "POST" and request.FILES.get("video"):
        try:
            video = request.FILES["video"]
            fs = FileSystemStorage(location="media/uploads/")
            filename = fs.save(video.name, video)
            video_path = fs.path(filename)
            
            print(f"Processing video: {video_path}")
            
            # Process video with vehicle and license plate detection
            rr = vdo_pross(video_path)
            print(f"Vehicle detection results: {rr}")
            
            # Interpolate data for better tracking
            rs = inter(rr, video_path)
            print("*"*100)
            print("Interpolated results:", rs)
            
            # Store results in session for result page
            request.session['processing_results'] = {
                'video_path': video_path,
                'csv_file': rr,
                'interpolated_csv': rs
            }
            
            return redirect("result")
            
        except Exception as e:
            print(f"Error processing video: {e}")
            # You could add error handling here, like displaying an error message
            return render(request, "home.html", {"error": f"Error processing video: {str(e)}"})

    return render(request, "home.html")



# import os
# import subprocess
# from django.core.files.storage import FileSystemStorage
# from django.shortcuts import render, redirect
# from .visualize_data import RealTimeLicensePlateDetector  # import your detector class

# def home(request):
#     if request.method == "POST" and request.FILES.get("video"):
#         video = request.FILES["video"]

#         fs = FileSystemStorage(location="media/uploads/")
#         filename = fs.save(video.name, video)
#         video_path = fs.path(filename)

#         # 1. Run interpolation script with uploaded video
#         subprocess.run(["python", "interpolate_data.py", video_path])

#         # 2. Run visualization script with uploaded video
#         subprocess.run(["python", "visualize_data.py", video_path])

#         return redirect("result")

#     return render(request, "home.html")


def result(request):
    # Get detection results from session
    detection_results = request.session.get('detection_results', {})
    video_path = request.session.get('video_path', '')
    csv_path = request.session.get('csv_path', '')
    
    # Django template doesn't provide a built-in `basename` filter, so
    # prepare these values in the view.
    video_basename = os.path.basename(video_path) if video_path else ''
    csv_basename = os.path.basename(csv_path) if csv_path else ''
    processed_video_url = request.session.get("processed_video_url", "")
    video_url = processed_video_url or (f"/media/uploads/{video_basename}" if video_basename else "")
    context = {
        "video_url": video_url,
        "detection_results": detection_results,
        "video_path": video_path,
        "csv_path": csv_path,
        "video_basename": video_basename,
        "csv_basename": csv_basename,
        "total_detections": len(detection_results),
    }
    
    return render(request, "result.html", context)




def detect(request):
    if request.method == "POST" and request.FILES.get("video") and request.FILES.get("csv_file"):
        video = request.FILES["video"]
        csv_file = request.FILES["csv_file"]

        fs = FileSystemStorage(location="media/uploads/")
        video_path = fs.save(video.name, video)
        video_full_path = fs.path(video_path)

        csv_path = fs.save(csv_file.name, csv_file)
        csv_full_path = fs.path(csv_path)

        print("video_path:", video_full_path)
        print("csv_file1:", csv_full_path)

        # Process video and CSV
        detection_results, annotated_video_path = num_plate(csv_full_path, video_full_path)
        print("Detection Results:", detection_results)

        # Store results in session or pass to result page
        request.session['detection_results'] = detection_results
        request.session['video_path'] = video_full_path
        request.session['csv_path'] = csv_full_path
        if annotated_video_path:
            annotated_name = os.path.basename(annotated_video_path)
            request.session["processed_video_url"] = f"/media/outputs/{annotated_name}"

        return redirect("result")

    return render(request, "detect.html")



# def detect(request):
#     if request.method == "POST" and request.FILES.get("video"):
#         video = request.FILES["video"]
#         fs = FileSystemStorage(location="media/uploads/")
#         filename = fs.save(video.name, video)
#         video_path = fs.path(filename)

#         csv_file = request.FILES["csv_file"]
#         fs1 = FileSystemStorage(location="media/uploads/")
#         filename1 = fs1.save(csv_file.name, csv_file)
#         csv_file1 = fs1.path(filename1)


#         print("video_path: ",video_path)
#         v_filename_with_ext = os.path.basename(video_path)      # vd_kxV5AkL.mov
#         # v_filename = os.path.splitext(v_filename_with_ext)[0]  # vd_kxV5AkL
#         print(v_filename_with_ext)

#         print("csv_file1: ",csv_file1)
#         c_filename_with_ext = os.path.basename(csv_file1)      # vd_kxV5AkL.mov
#         # c_filename = os.path.splitext(c_filename_with_ext)[0]  # vd_kxV5AkL
#         print(c_filename_with_ext)

#         # rr = num_plate(c_filename_with_ext,v_filename_with_ext)
#         # print(rr)
       

#         # return redirect("result")

#     return render(request, "detect.html")

# Create your views here.
