import logging
import random
import threading
import time
from queue import Queue
from typing import List
from flask import Flask, jsonify, request, render_template
import numpy as np
from sklearn.linear_model import LinearRegression
import os

# --- Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# The Flask application name
app = Flask(__name__)

# -------------------------
# Virtual Machine Class
# -------------------------
class VirtualMachine:
    """Represents a VM Instance, either On-Demand or Spot."""
    def __init__(self, vm_id, is_spot=False, vm_type="t2.medium"):
        self.vm_id = vm_id
        self.status = "OFF"  # OFF, ON, BUSY
        self.is_spot = is_spot
        self.vm_type = "t2.spot" if is_spot else vm_type
        self.cpu_util = 0.0
        self.assigned_requests = 0
        self.start_time = None

    def start(self):
        self.status = "ON"
        self.start_time = time.time()
        vm_label = "Spot" if self.is_spot else "On-Demand"
        logging.info(f"[{threading.current_thread().name}] VM {self.vm_id} ({vm_label}) started.")

    def terminate(self):
        self.status = "OFF"
        self.cpu_util = 0.0
        self.assigned_requests = 0
        self.start_time = None
        vm_label = "Spot" if self.is_spot else "On-Demand"
        logging.info(f"[{threading.current_thread().name}] VM {self.vm_id} ({vm_label}) terminated.")

    def process_request(self, request_id):
        """Simulates processing a user request."""
        if self.status == "OFF":
            self.start()
        
        self.status = "BUSY"
        self.assigned_requests += 1
        # Spot VMs have slightly variable performance (1.2x factor)
        processing_time = random.uniform(0.1, 0.4) * (1.2 if self.is_spot else 1.0)
        time.sleep(processing_time) 
        self.assigned_requests = max(0, self.assigned_requests - 1)
        self.status = "ON"
        logging.info(f"[{threading.current_thread().name}] VM {self.vm_id} processed request {request_id} in {processing_time:.2f}s.")
        return processing_time

# -------------------------
# Global State & Configuration
# -------------------------
# Initialize the VM fleet
vm_pool: List[VirtualMachine] = [
    VirtualMachine("cm-vm-0", is_spot=False),
    VirtualMachine("cm-vm-1", is_spot=True)
]
for vm in vm_pool:
    vm.start()

request_queue = Queue()
load_balancer_mode = "least_connections" 
current_vm_index = 0

# Metrics History (for dashboard and predictive model)
metrics_history = {
    "cpu": [0.0],
    "request_count": [0],
    "active_vms": [len([vm for vm in vm_pool if vm.status != "OFF"])],
    "timestamp": [time.time()]
}

scaling_cooldown = 0
COOLDOWN_PERIOD = 10    # Minimum seconds between scaling actions
PREDICTION_WINDOW = 5   # Data points used for prediction
MAX_VM_CAP = 15
MAX_SPOT_RATIO = 0.5    # Max 50% of active VMs can be Spot

# -------------------------
# Predictive Scaler (Linear Regression Model)
# -------------------------
class PredictiveScaler:
    """Uses linear regression to predict future request load."""
    def __init__(self):
        self.model = LinearRegression()

    def update_model(self, historical_requests):
        """Fits the model with current historical request data."""
        if len(historical_requests) < PREDICTION_WINDOW + 1:
            return None
        
        # Create sliding window dataset for training
        X, y = [], []
        for i in range(len(historical_requests) - PREDICTION_WINDOW):
            X.append(historical_requests[i:i+PREDICTION_WINDOW])
            y.append(historical_requests[i+PREDICTION_WINDOW])
        
        X = np.array(X)
        y = np.array(y)
        
        if X.size == 0:
            return None
        
        try:
            self.model.fit(X, y)
        except Exception as e:
            logging.warning(f"Predictive model fit failed: {e}")
        return self.model

    def predict(self, recent_requests):
        """Predicts the next request count."""
        if len(recent_requests) < PREDICTION_WINDOW:
            return None
        try:
            recent = np.array(recent_requests[-PREDICTION_WINDOW:]).reshape(1, -1)
            prediction = self.model.predict(recent)
            return max(0, prediction[0])
        except Exception as e:
            logging.warning(f"Predictive model predict failed: {e}")
            return None

predictive_scaler = PredictiveScaler()

# -------------------------
# Load Balancer 
# -------------------------
def hybrid_load_balancer():
    """Routes incoming requests based on Least Connections algorithm."""
    global current_vm_index
    active_vms = [vm for vm in vm_pool if vm.status in ("ON", "BUSY")] 
    if not active_vms:
        return None
    
    if load_balancer_mode == "least_connections":
        # Find the VM with the least currently assigned requests
        selected_vm = min(active_vms, key=lambda vm: vm.assigned_requests)
    else:  # round_robin
        selected_vm = active_vms[current_vm_index % len(active_vms)]
        current_vm_index = (current_vm_index + 1) % len(active_vms)
    return selected_vm

# -------------------------
# Auto-scaling & Cost Optimization Engine 
# -------------------------
def auto_scaling_engine():
    """Handles scale-out (predictive/reactive) and scale-in (cost-optimized)."""
    global scaling_cooldown, vm_pool
    if time.time() < scaling_cooldown:
        return
    
    active_vms = [vm for vm in vm_pool if vm.status in ("ON", "BUSY")]
    active_spot_vms = [vm for vm in active_vms if vm.is_spot]
    total_active_count = len(active_vms)
    avg_cpu = np.mean([vm.cpu_util for vm in active_vms]) if active_vms else 0.0

    # 1. SCALE-OUT LOGIC 
    scale_out = False
    
    # Reactive Threshold Check: High CPU
    if avg_cpu > 80 and total_active_count < MAX_VM_CAP:
        scale_out = True
        logging.info(f"SCALE-OUT TRIGGER: Reactive (Avg CPU {avg_cpu:.1f}% > 80%)")
    
    # Proactive Predictive Check
    recent_requests = metrics_history['request_count'][-PREDICTION_WINDOW:]
    predicted_requests = predictive_scaler.predict(recent_requests)
    
    if predicted_requests is not None and predicted_requests > 0:
        # Simple VM capacity model: 1 VM handles ~10 concurrent requests
        required_vms_predictive = max(1, int(predicted_requests / 10) + (1 if predicted_requests % 10 > 3 else 0))
        if required_vms_predictive > total_active_count and total_active_count < MAX_VM_CAP:
            scale_out = True
            logging.info(f"SCALE-OUT TRIGGER: Predictive (Predicted {predicted_requests:.1f} reqs -> need {required_vms_predictive} VMs).")

    if scale_out:
        new_vm_id = f"cm-vm-{len(vm_pool)}"
        
        # Cost Optimization: Determine if Spot or On-Demand should be launched
        current_spot_ratio = len(active_spot_vms) / total_active_count if total_active_count > 0 else 0
        can_launch_spot = current_spot_ratio < MAX_SPOT_RATIO
        
        if can_launch_spot:
            new_vm = VirtualMachine(new_vm_id, is_spot=True)
            logging.info(f"SCALE-OUT ACTION: Launched SPOT VM {new_vm_id} (Cost Optimized).")
        else:
            new_vm = VirtualMachine(new_vm_id, is_spot=False)
            logging.info(f"SCALE-OUT ACTION: Launched ON-DEMAND VM {new_vm_id} (Resilience Priority).")
            
        vm_pool.append(new_vm)
        new_vm.start()
        scaling_cooldown = time.time() + COOLDOWN_PERIOD
        return 
        
    # 2. SCALE-IN LOGIC 
    scale_in = False
    
    # Threshold check: Low CPU and plenty of capacity
    if avg_cpu < 20 and total_active_count > 2:
        scale_in = True
        logging.info(f"SCALE-IN TRIGGER: Avg CPU {avg_cpu:.1f}% < 20%")
    
    if scale_in:
        # Find an idle VM (assigned_requests == 0)
        idle_vms = [vm for vm in active_vms if vm.assigned_requests == 0]
        
        if idle_vms:
            # Cost Optimization: Prioritize terminating Spot VMs first, then the oldest On-Demand VM.
            spot_candidates = [vm for vm in idle_vms if vm.is_spot]
            
            if spot_candidates:
                # Terminate any idle spot VM
                termination_candidate = spot_candidates[0]
            else:
                # Terminate the oldest running idle On-Demand VM
                ondemand_candidates = sorted([vm for vm in idle_vms if not vm.is_spot], key=lambda vm: vm.start_time)
                if ondemand_candidates:
                    termination_candidate = ondemand_candidates[0]
                else:
                    return 
            
            termination_candidate.terminate()
            scaling_cooldown = time.time() + COOLDOWN_PERIOD
            logging.info(f"SCALE-IN ACTION: Terminated idle VM {termination_candidate.vm_id} (Cost Optimized).")


# -------------------------
# Metrics Collector Thread
# -------------------------
def metrics_collector():
    """Runs continuously to update metrics, simulate failures, and trigger scaling."""
    while True:
        time.sleep(3) # Collect metrics every 3 seconds
        
        # 1. Spot Instance Failure Simulation (2% chance of interruption)
        for vm in vm_pool:
            if vm.is_spot and vm.status in ("ON", "BUSY"):
                if random.random() < 0.02: 
                    logging.warning(f"SPOT FAILURE: VM {vm.vm_id} interrupted (simulated).")
                    vm.terminate()
                    break 

        # 2. Standard Metrics Collection
        active_vms = [vm for vm in vm_pool if vm.status in ("ON", "BUSY")]
        total_requests = sum(vm.assigned_requests for vm in active_vms)
        
        # Update cpu_util simulated
        for vm in active_vms:
            # Simulate CPU based on assigned load + random noise
            noise_range = (-10, 10) if vm.is_spot else (-5, 5)
            # 1 request -> ~12% base CPU load
            vm.cpu_util = min(100.0, vm.assigned_requests * 12 + random.uniform(*noise_range))

        avg_cpu = float(np.mean([vm.cpu_util for vm in active_vms])) if active_vms else 0.0

        # Update historical data (keeping last 50 data points for the chart)
        metrics_history['cpu'].append(avg_cpu)
        metrics_history['request_count'].append(total_requests)
        metrics_history['active_vms'].append(len(active_vms))
        metrics_history['timestamp'].append(time.time())
        
        for key in metrics_history:
             metrics_history[key] = metrics_history[key][-50:]

        # 3. Execution of Intelligent Engines
        predictive_scaler.update_model(metrics_history['request_count'])
        auto_scaling_engine()
        logging.info(f"METRICS: Active VMs: {len(active_vms)}, Total Requests: {total_requests}, Avg CPU: {avg_cpu:.1f}%")

# Start metrics thread
metrics_thread = threading.Thread(target=metrics_collector, daemon=True, name="Metrics-Engine")
metrics_thread.start()

# -------------------------
# HTTP Routes 
# -------------------------
@app.route("/", methods=["GET"])
def home():
    """Renders the HTML dashboard."""
    return render_template("index.html")

@app.route("/api/request", methods=["POST"])
def handle_request():
    """Handles incoming user requests using the Load Balancer."""
    data = request.get_json() or {}
    request_id = data.get("request_id", f"req-{random.randint(1000,9999)}")
    request_queue.put(request_id)

    selected_vm = hybrid_load_balancer()
    if not selected_vm:
        return jsonify({"error": "No available VMs. System scaled down."}), 503

    # Process the request (runs in the web thread for simplicity)
    processing_time = selected_vm.process_request(request_id)
    request_queue.get() # Request processed

    return jsonify({
        "status": "Processed",
        "request_id": request_id,
        "vm_id": selected_vm.vm_id,
        "is_spot": selected_vm.is_spot,
        "vm_type": selected_vm.vm_type,
        "processing_time": f"{processing_time:.2f}s"
    })

@app.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    """Provides real-time metrics for the dashboard."""
    vm_status = [{
        "vm_id": vm.vm_id, 
        "status": vm.status, 
        "cpu_util": vm.cpu_util, 
        "requests": vm.assigned_requests,
        "is_spot": vm.is_spot,
        "vm_type": vm.vm_type 
    } for vm in vm_pool]
    
    active_vms = [vm for vm in vm_pool if vm.status in ("ON", "BUSY")]

    return jsonify({
        "app_name": "Cloud Manager Pro: Hybrid Autoscaler",
        "total_vms": len(vm_pool),
        "active_vms": len(active_vms),
        "active_spot_vms": len([vm for vm in active_vms if vm.is_spot]), 
        "queue_size": request_queue.qsize(),
        "load_balancer_mode": load_balancer_mode,
        "vm_status": vm_status,
        "recent_avg_cpu": metrics_history['cpu'][-1] if metrics_history['cpu'] else 0,
        "metrics_history": {
            "cpu": metrics_history['cpu'], 
            "request_count": metrics_history['request_count'],
            "active_vms": metrics_history['active_vms']
        }
    })

@app.route("/api/scale", methods=["POST"])
def manual_scale():
    """Allows manual scale-out and scale-in for demonstration."""
    data = request.get_json() or {}
    action = data.get("action")
    is_spot = data.get("is_spot", False) 
    
    active_vms = [vm for vm in vm_pool if vm.status in ("ON", "BUSY")]

    if action == "out":
        if len(active_vms) >= MAX_VM_CAP:
            return jsonify({"error": f"Maximum VM capacity reached ({MAX_VM_CAP} VMs)."}), 400
        
        new_vm_id = f"cm-vm-{len(vm_pool)}"
        new_vm = VirtualMachine(new_vm_id, is_spot=is_spot)
        vm_pool.append(new_vm)
        new_vm.start()
        return jsonify({"message": f"Scaled out. New VM: {new_vm_id} ({new_vm.vm_type})"})
        
    elif action == "in" and len(active_vms) > 1:
        idle_vms = sorted([vm for vm in active_vms if vm.assigned_requests == 0], key=lambda vm: vm.is_spot, reverse=True)
        
        if idle_vms:
            vm_to_terminate = idle_vms[0]
            vm_to_terminate.terminate()
            return jsonify({"message": f"Scaled in. Terminated VM: {vm_to_terminate.vm_id}"})
        else:
             return jsonify({"error": "All active VMs are busy. Cannot scale in yet."}), 400
             
    return jsonify({"error": "Invalid action or cannot scale below 1 VM"}), 400

# -------------------------
# Run Server
# -------------------------
if __name__ == "__main__":
    logging.info("Starting Cloud Manager Pro API...")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)