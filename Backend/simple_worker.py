import os
import time
import json
import redis
from utils.tasks import process_image

# Set environment variables to prevent forking issues on macOS
os.environ['OBJC_DISABLE_INITIALIZE_FORK_SAFETY'] = 'YES'
os.environ['PYTORCH_ENABLE_MPS_FALLBACK'] = '1'

# Configure Redis connection
redis_conn = redis.Redis(host='localhost', port=6379, db=0)

def simple_worker():
    """Simple worker that processes jobs without forking"""
    print("Simple worker started, listening for jobs...")
    
    while True:
        try:
            # Check for pending jobs
            pending_jobs = redis_conn.lrange('pending_jobs', 0, 0)
            
            if pending_jobs:
                # Get the first pending job
                job_data = json.loads(pending_jobs[0])
                job_id = job_data['job_id']
                image_path = job_data['image_path']
                
                print(f"Processing job: {job_id}")
                
                # Process the job directly (no forking)
                try:
                    result = process_image(image_path, job_id)
                    print(f"Job {job_id} completed successfully")
                except Exception as e:
                    print(f"Job {job_id} failed: {str(e)}")
                    # Store error result
                    error_response = {
                        'status': 'error',
                        'error': str(e)
                    }
                    redis_conn.setex(f"job_result:{job_id}", 3600, json.dumps(error_response))
                
                # Remove the job from pending queue
                redis_conn.lpop('pending_jobs')
                
            else:
                # No jobs, wait a bit
                time.sleep(1)
                
        except Exception as e:
            print(f"Worker error: {str(e)}")
            time.sleep(5)

if __name__ == '__main__':
    # Create required directories
    os.makedirs("temp", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    
    simple_worker() 