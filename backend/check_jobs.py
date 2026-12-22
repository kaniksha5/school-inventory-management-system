"""Exercise the running Celery worker and its Redis result backend."""
import argparse
from app.worker import worker_ping, run_forecasts

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--forecast", action="store_true", help="Also enqueue a real forecast job")
    args = parser.parse_args()
    ping = worker_ping.delay()
    print("Worker ping:", ping.get(timeout=20))
    if args.forecast:
        job = run_forecasts.delay()
        value = job.get(timeout=30, propagate=False)
        print("Forecast status:", job.state)
        print("Forecast result:", type(value).__name__ if isinstance(value, Exception) else value)

if __name__ == "__main__":
    main()
