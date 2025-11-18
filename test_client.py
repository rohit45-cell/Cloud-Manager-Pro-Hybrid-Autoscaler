import requests
import json
import time
import random
import threading

BASE_URL = "http://localhost:5000"

def send_request(request_id):
    """Sends a single concurrent request to the cloud system."""
    try:
        payload = {"request_id": f"test-req-{request_id}"}
        # Using a timeout of 15 seconds to catch heavily delayed responses
        response = requests.post(f"{BASE_URL}/api/request", json=payload, timeout=15)
        if response.status_code == 200:
            result = response.json()
            vm_type = "SPOT" if result.get('is_spot') else "ON-DEMAND"
            print(f"✓ Request {request_id} processed by {result['vm_id']} ({vm_type}) in {result['processing_time']}")
        else:
            print(f"✗ Request {request_id} FAILED ({response.status_code}). Error: {response.json().get('error', 'Unknown Error')}")
    except requests.exceptions.Timeout:
         print(f"✗ Request {request_id} TIMED OUT. System latency too high (15s timeout).")
    except Exception as e:
        print(f"✗ Request {request_id} CONNECTION ERROR: {str(e)}")

def test_auto_scaling():
    """Runs a structured test to drive traffic and test scaling."""
    print("=" * 70)
    print("=== Cloud Manager Pro: Starting Auto-Scaling Test Simulation ===")
    
    # Phase 1: Low load (5 requests) - Test Scale-In
    print("\n--- Phase 1: Low Load (5 requests, 1.5s interval) ---")
    for i in range(5):
        send_request(i)
        time.sleep(1.5)
    
    print("\n... Waiting 10s for Scale-In Engine to check for idle VMs ...")
    time.sleep(10)
    
    # Phase 2: Medium load (20 requests, moderate intervals) - Test Spot Scale-Out
    print("\n--- Phase 2: Medium Load (20 requests, 0.4s interval) - Expect Scale-Out ---")
    threads = []
    for i in range(5, 25):
        t = threading.Thread(target=send_request, args=(i,))
        threads.append(t)
        t.start()
        time.sleep(0.4) 
    
    for t in threads:
        t.join()
    
    # Phase 3: High load burst (30 concurrent requests) - Test Resilience & Max Capacity
    print("\n--- Phase 3: High Load Burst (30 concurrent requests, 0.1s interval) ---")
    threads = []
    for i in range(25, 55):
        t = threading.Thread(target=send_request, args=(i,))
        threads.append(t)
        t.start()
        time.sleep(0.1) 
    
    for t in threads:
        t.join()
    
    print("\n=== Auto-Scaling Test Load Complete ===")
    print("=" * 70)

def check_system_status():
    """Fetches and prints the final system status."""
    try:
        response = requests.get(f"{BASE_URL}/api/dashboard")
        if response.status_code == 200:
            status = response.json()
            print("\n=== FINAL SYSTEM STATUS REPORT ===")
            print(f"App Name: {status.get('app_name', 'N/A')}")
            print(f"Total VMs in pool: {status['total_vms']}")
            print(f"Active VMs: {status['active_vms']} (Spot: {status['active_spot_vms']})")
            print(f"Queue Size: {status['queue_size']}")
            print(f"Recent Avg CPU: {status['recent_avg_cpu']:.2f}%")
            
            print("\n--- VM Details ---")
            for vm in status['vm_status']:
                vm_type = "SPOT" if vm['is_spot'] else "ON-DEMAND"
                print(f"  {vm['vm_id']} ({vm_type}): {vm['status']} | CPU: {vm['cpu_util']:.2f}% | Req: {vm['requests']}")
        else:
            print("Failed to get final system status")
    except Exception as e:
        print(f"Error checking system status: {e}")

if __name__ == "__main__":
    print("Cloud Manager Pro Test Client Initialized.")
    time.sleep(3) # Wait for server startup
    
    test_auto_scaling()
    
    # Give the system time to react to the high load and scale down
    print("\nWaiting 15s for Predictive Scaling and Scale-In logic to execute...")
    time.sleep(15)
    
    check_system_status()