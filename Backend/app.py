# app.py
import os
import tempfile
import time
import uuid
import json
from flask import Flask, request, send_file, jsonify
import cv2
from flask_cors import CORS
from redis import Redis
import json
import uuid
from utils.tasks import process_image

# Set environment variables to prevent forking issues on macOS
os.environ['OBJC_DISABLE_INITIALIZE_FORK_SAFETY'] = 'YES'
os.environ['PYTORCH_ENABLE_MPS_FALLBACK'] = '1'

app = Flask(__name__)
CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"], supports_credentials=True, resources={r"/*": {"origins": "*"}})

# Initialize Redis connection
redis_conn = Redis(host='localhost', port=6379, db=0)


@app.route('/detect_rooftops', methods=['POST', 'OPTIONS'])
def detect_rooftops():
    if request.method == 'OPTIONS':
        response = jsonify({})
        response.headers.add('Access-Control-Allow-Origin', 'http://localhost:5173')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
        response.headers.add('Access-Control-Allow-Methods', 'POST, OPTIONS')
        return response
    
    print("Request files:", request.files)
    print("Request.form:", request.form)
    
    if len(request.files) == 0:
        return jsonify({
            'error': 'No files uploaded',
            'details': 'Make sure you are sending the file with key "image" in form-data'
        }), 400
    
    if 'image' not in request.files:
        return jsonify({
            'error': 'No image uploaded',
            'available_keys': list(request.files.keys()),
            'instructions': 'Use key "image" when uploading the file'
        }), 400
    
    uploaded_file = request.files['image']
    
    if uploaded_file.filename == '':
        return jsonify({
            'error': 'No selected file',
            'details': 'Filename is empty. Make sure you selected a valid image file'
        }), 400
    
    try:
        # Create a directory for temporary files if it doesn't exist
        os.makedirs("temp", exist_ok=True)
        
        # Generate unique job ID
        job_id = str(uuid.uuid4())
        
        # Save uploaded file with job ID in the filename
        temp_image_path = os.path.join("temp", f"{job_id}_{uploaded_file.filename}")
        uploaded_file.save(temp_image_path)
        print(f"Saved file to {temp_image_path}")
        
        # Test if file is a valid image
        test_image = cv2.imread(temp_image_path)
        if test_image is None:
            return jsonify({
                'error': 'Invalid image file',
                'details': 'The uploaded file could not be read as an image'
            }), 400
        
        print(f"Image validated, size: {test_image.shape}")
        
        # Queue the job using simple Redis queue
        try:
            job_data = {
                'job_id': job_id,
                'image_path': temp_image_path
            }
            # Add job to pending queue
            redis_conn.lpush('pending_jobs', json.dumps(job_data))
            print(f"Job enqueued with ID: {job_id}")
            
            return jsonify({
                'status': 'processing',
                'job_id': job_id,
                'message': 'Your image is being processed. Check status at /job_status/{job_id}'
            }), 202
        except Exception as job_error:
            print(f"Error enqueueing job: {str(job_error)}")
            return jsonify({
                'error': 'Job queue error',
                'details': str(job_error)
            }), 500
    
    except Exception as e:
        import traceback
        print(f"Processing failed: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'error': 'Processing failed',
            'details': str(e)
        }), 500

# Rest of the app.py code remains the same...
@app.route('/job_status/<job_id>', methods=['GET'])
def job_status(job_id):
    """Check the status of a job"""
    try:
        # Check if the result is in Redis
        result_data = redis_conn.get(f"job_result:{job_id}")
        if result_data:
            result = json.loads(result_data)
            return jsonify(result), 200
        
        # Check if job is still in pending queue
        pending_jobs = redis_conn.lrange('pending_jobs', 0, -1)
        job_in_queue = False
        for job_data in pending_jobs:
            try:
                job_info = json.loads(job_data)
                if job_info.get('job_id') == job_id:
                    job_in_queue = True
                    break
            except:
                continue
        
        if job_in_queue:
            return jsonify({
                'status': 'processing',
                'message': 'Job is in queue and will be processed soon'
            }), 200
        else:
            return jsonify({
                'status': 'not_found',
                'message': f'No job found with ID {job_id}'
            }), 404
            
    except Exception as e:
        return jsonify({
            'error': 'Error checking job status',
            'details': str(e)
        }), 500


@app.route('/get_result_image/<job_id>', methods=['GET'])
def get_result_image(job_id):
    try:
        # Check if job result exists
        result_data = redis_conn.get(f"job_result:{job_id}")
        if not result_data:
            return jsonify({'error': 'Job not found or results expired'}), 404
            
        # Get image path from job result
        result = json.loads(result_data)
        if 'image_path' not in result or result.get('status') != 'completed':
            return jsonify({'error': 'Result image not available'}), 404
            
        return send_file(result['image_path'], mimetype='image/png')
    except FileNotFoundError:
        return jsonify({'error': 'Result image file not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/get_report/<job_id>', methods=['GET'])
def get_report(job_id):
    try:
        # Check if job result exists
        result_data = redis_conn.get(f"job_result:{job_id}")
        if not result_data:
            return jsonify({'error': 'Job not found or results expired'}), 404
            
        # Get report path from job result
        result = json.loads(result_data)
        if 'report_path' not in result or result.get('status') != 'completed':
            return jsonify({'error': 'Report not available'}), 404
            
        return send_file(result['report_path'], mimetype='text/plain')
    except FileNotFoundError:
        return jsonify({'error': 'Report file not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    # Create required directories
    os.makedirs("temp", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    app.run(debug=True, port=5001)