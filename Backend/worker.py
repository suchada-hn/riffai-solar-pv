import os
import redis
from rq import Worker, Queue
import multiprocessing

# Set environment variables to prevent forking issues on macOS
os.environ['OBJC_DISABLE_INITIALIZE_FORK_SAFETY'] = 'YES'
os.environ['PYTORCH_ENABLE_MPS_FALLBACK'] = '1'

# Force multiprocessing to use 'spawn' instead of 'fork' on macOS
if hasattr(multiprocessing, 'set_start_method'):
    try:
        multiprocessing.set_start_method('spawn', force=True)
    except RuntimeError:
        pass

# Configure Redis connection
redis_conn = redis.Redis(host='localhost', port=6379, db=0)

# Define which queues this worker should process
listen = ['rooftop_detection']

if __name__ == '__main__':
    # Create required directories
    os.makedirs("temp", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    
    # Start the worker with specific configuration to avoid forking issues
    queues = [Queue(name, connection=redis_conn) for name in listen]
    worker = Worker(queues, connection=redis_conn, job_timeout=300, disable_default_exception_handler=True)
    print(f"Worker started, listening to queues: {listen}")
    worker.work()