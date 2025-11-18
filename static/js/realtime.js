// Real-time Dashboard JavaScript
class CloudDashboard {
    constructor() {
        this.socket = null;
        this.charts = {};
        this.events = [];
        this.isConnected = false;
        this.initialize();
    }

    initialize() {
        this.initializeSocket();
        this.initializeCharts();
        this.initializeEventListeners();
        this.loadInitialData();
        this.startPeriodicUpdates();
    }

    initializeSocket() {
        this.socket = io();
        
        this.socket.on('connect', () => {
            this.updateConnectionStatus(true);
            this.addEvent('Connected to cloud system', 'info');
        });

        this.socket.on('disconnect', () => {
            this.updateConnectionStatus(false);
            this.addEvent('Disconnected from cloud system', 'warning');
        });

        this.socket.on('real_time_metrics', (data) => {
            this.updateRealTimeMetrics(data);
        });

        this.socket.on('scaling_event', (data) => {
            this.handleScalingEvent(data);
        });

        this.socket.on('spot_interruption', (data) => {
            this.handleSpotInterruption(data);
        });

        this.socket.on('request_completed', (data) => {
            this.handleRequestCompleted(data);
        });

        this.socket.on('vm_status_update', (data) => {
            this.handleVmStatusUpdate(data);
        });
    }

    initializeCharts() {
        // Metrics Chart
        const metricsCtx = document.getElementById('metricsChart').getContext('2d');
        this.charts.metrics = new Chart(metricsCtx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [
                    {
                        label: 'CPU Utilization (%)',
                        data: [],
                        borderColor: 'rgb(220, 53, 69)',
                        backgroundColor: 'rgba(220, 53, 69, 0.1)',
                        tension: 0.4,
                        fill: true
                    },
                    {
                        label: 'Active Requests',
                        data: [],
                        borderColor: 'rgb(23, 162, 184)',
                        backgroundColor: 'rgba(23, 162, 184, 0.1)',
                        tension: 0.4,
                        fill: true
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    mode: 'index',
                    intersect: false
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(0, 0, 0, 0.1)'
                        }
                    },
                    x: {
                        grid: {
                            display: false
                        }
                    }
                }
            }
        });

        // Cost Chart
        const costCtx = document.getElementById('costChart').getContext('2d');
        this.charts.cost = new Chart(costCtx, {
            type: 'doughnut',
            data: {
                labels: ['Spot Instances', 'On-Demand Instances'],
                datasets: [{
                    data: [0, 0],
                    backgroundColor: [
                        'rgb(255, 193, 7)',
                        'rgb(0, 123, 255)'
                    ],
                    borderWidth: 2,
                    borderColor: 'var(--card-background)'
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }

    initializeEventListeners() {
        // Scale buttons
        document.getElementById('btnScaleOut').addEventListener('click', () => {
            this.scale('out');
        });

        document.getElementById('btnScaleIn').addEventListener('click', () => {
            this.scale('in');
        });

        // Scale out options
        document.querySelectorAll('[data-scale-type]').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                const scaleType = e.target.closest('[data-scale-type]').dataset.scaleType;
                this.scale('out', scaleType === 'spot');
            });
        });

        // Load balancer mode
        document.querySelectorAll('[data-lb-mode]').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const mode = e.target.dataset.lbMode;
                this.setLoadBalancerMode(mode);
            });
        });

        // Send request
        document.getElementById('sendReq').addEventListener('click', () => {
            this.sendRequest();
        });

        // Theme toggle
        document.getElementById('themeToggle').addEventListener('click', () => {
            this.toggleTheme();
        });

        // Clear events
        document.getElementById('clearEvents').addEventListener('click', () => {
            this.clearEvents();
        });

        // Metric buttons
        document.querySelectorAll('[data-metric]').forEach(btn => {
            btn.addEventListener('click', (e) => {
                this.switchMetric(e.target.dataset.metric);
            });
        });

        // Enter key for request input
        document.getElementById('reqId').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendRequest();
            }
        });
    }

    async loadInitialData() {
        try {
            const response = await fetch('/api/dashboard');
            const data = await response.json();
            this.updateDashboard(data);
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    }

    updateDashboard(data) {
        // Update overview cards
        document.getElementById('totalVMs').textContent = data.total_vms;
        document.getElementById('activeVMs').textContent = data.active_vms;
        document.getElementById('spotVMs').textContent = data.active_spot_vms;
        document.getElementById('queueSize').textContent = data.queue_size;
        document.getElementById('avgCPU').textContent = `${data.recent_avg_cpu.toFixed(1)}%`;
        
        // Update cost information
        if (data.cost_data) {
            document.getElementById('costSavings').textContent = `$${data.cost_data.savings_per_hour.toFixed(2)}`;
            document.getElementById('currentCost').textContent = `$${data.cost_data.total_cost_per_hour.toFixed(2)}`;
            document.getElementById('spotSavings').textContent = `$${data.cost_data.savings_per_hour.toFixed(2)}`;
            document.getElementById('savingsPercent').textContent = `${data.cost_data.savings_percentage.toFixed(1)}%`;
            document.getElementById('systemUptime').textContent = this.formatUptime(data.system_uptime);
            
            // Update cost chart
            this.charts.cost.data.datasets[0].data = [
                data.cost_data.spot_count,
                data.cost_data.ondemand_count
            ];
            this.charts.cost.update();
        }

        // Update VM list
        this.updateVmList(data.vm_status);

        // Update metrics chart
        this.updateMetricsChart(data.metrics_history);
    }

    updateVmList(vmStatus) {
        const vmList = document.getElementById('vmList');
        const vmCount = document.getElementById('vmCount');
        
        vmList.innerHTML = '';
        vmCount.textContent = vmStatus.length;

        vmStatus.forEach(vm => {
            const vmCard = this.createVmCard(vm);
            vmList.appendChild(vmCard);
        });
    }

    createVmCard(vm) {
        const card = document.createElement('div');
        card.className = `vm-card ${vm.is_spot ? 'spot-instance' : ''} ${vm.status.toLowerCase()}`;
        
        const statusIcon = this.getStatusIcon(vm.status);
        const typeIcon = vm.is_spot ? '⚡' : '🛡️';
        const statusClass = this.getStatusClass(vm.status);
        
        card.innerHTML = `
            <div class="d-flex justify-content-between align-items-start mb-2">
                <div>
                    <strong>${vm.vm_id}</strong>
                    <span class="badge bg-${vm.is_spot ? 'warning' : 'primary'} ms-2">${typeIcon} ${vm.vm_type}</span>
                </div>
                <span class="badge bg-${statusClass}">${statusIcon} ${vm.status}</span>
            </div>
            <div class="vm-info">
                <div>CPU: <strong>${vm.cpu_util}%</strong></div>
                <div>Current Requests: <strong>${vm.requests}</strong></div>
                <div>Total Processed: <strong>${vm.total_processed}</strong></div>
                <div>Uptime: <strong>${this.formatUptime(vm.uptime)}</strong></div>
            </div>
        `;

        return card;
    }

    getStatusIcon(status) {
        switch(status.toLowerCase()) {
            case 'on': return '🟢';
            case 'busy': return '🟡';
            case 'off': return '🔴';
            default: return '⚪';
        }
    }

    getStatusClass(status) {
        switch(status.toLowerCase()) {
            case 'on': return 'success';
            case 'busy': return 'warning';
            case 'off': return 'secondary';
            default: return 'secondary';
        }
    }

    updateMetricsChart(history) {
        const labels = history.cpu.map((_, index) => index + 1);
        
        this.charts.metrics.data.labels = labels;
        this.charts.metrics.data.datasets[0].data = history.cpu;
        this.charts.metrics.data.datasets[1].data = history.request_count;
        
        this.charts.metrics.update();
    }

    updateRealTimeMetrics(data) {
        // Update overview cards in real-time
        document.getElementById('avgCPU').textContent = `${data.avg_cpu.toFixed(1)}%`;
        
        // Add data to charts
        const timestamp = new Date(data.timestamp * 1000).toLocaleTimeString();
        
        if (this.charts.metrics.data.labels.length > 20) {
            this.charts.metrics.data.labels.shift();
            this.charts.metrics.data.datasets.forEach(dataset => dataset.data.shift());
        }
        
        this.charts.metrics.data.labels.push(timestamp);
        this.charts.metrics.data.datasets[0].data.push(data.avg_cpu);
        this.charts.metrics.data.datasets[1].data.push(data.total_requests);
        
        this.charts.metrics.update();
    }

    async scale(action, isSpot = false) {
        try {
            const payload = { action };
            if (action === 'out' && isSpot !== undefined) {
                payload.is_spot = isSpot;
            }
            
            const response = await fetch('/api/scale', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            
            const result = await response.json();
            
            if (response.ok) {
                this.addEvent(result.message, 'scaling');
            } else {
                this.addEvent(`Scale ${action} failed: ${result.error}`, 'error');
            }
            
            // Refresh dashboard
            this.loadInitialData();
        } catch (error) {
            this.addEvent(`Scale ${action} error: ${error.message}`, 'error');
        }
    }

    async sendRequest() {
        const reqIdInput = document.getElementById('reqId');
        const resultDiv = document.getElementById('reqResult');
        const requestId = reqIdInput.value.trim();
        
        const payload = requestId ? { request_id: requestId } : {};
        
        resultDiv.textContent = 'Sending request...';
        resultDiv.className = 'request-result text-info';
        
        try {
            const response = await fetch('/api/request', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            
            const result = await response.json();
            
            if (response.ok) {
                resultDiv.textContent = JSON.stringify(result, null, 2);
                resultDiv.className = 'request-result text-success';
                this.addEvent(`Request ${result.request_id} completed by ${result.vm_id}`, 'request-completed');
            } else {
                resultDiv.textContent = `Error: ${result.error}`;
                resultDiv.className = 'request-result text-danger';
            }
        } catch (error) {
            resultDiv.textContent = `Request failed: ${error.message}`;
            resultDiv.className = 'request-result text-danger';
        }
        
        reqIdInput.value = '';
        this.loadInitialData();
    }

    async setLoadBalancerMode(mode) {
        // Update UI
        document.querySelectorAll('[data-lb-mode]').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.lbMode === mode);
        });
        
        // In a real implementation, you would send this to the server
        this.addEvent(`Load balancer mode changed to: ${mode}`, 'info');
    }

    handleScalingEvent(data) {
        const actionText = data.action.replace('_', ' ');
        this.addEvent(`Scaling: ${actionText} - VM ${data.vm_id} (${data.is_spot ? 'Spot' : 'On-Demand'})`, 'scaling');
        this.loadInitialData();
    }

    handleSpotInterruption(data) {
        this.addEvent(`Spot instance interruption: VM ${data.vm_id} was terminated`, 'spot-interruption');
        this.loadInitialData();
    }

    handleRequestCompleted(data) {
        this.addEvent(`Request ${data.request_id} completed by ${data.vm_id} (${data.processing_time}s)`, 'request-completed');
    }

    handleVmStatusUpdate(data) {
        this.addEvent(`VM ${data.vm_id} ${data.action}`, 'info');
        this.loadInitialData();
    }

    addEvent(message, type = 'info') {
        const eventsLog = document.getElementById('eventsLog');
        const eventItem = document.createElement('div');
        
        eventItem.className = `event-item ${type}`;
        eventItem.innerHTML = `
            <i class="bi bi-${this.getEventIcon(type)}"></i>
            <span>${new Date().toLocaleTimeString()} - ${message}</span>
        `;
        
        eventsLog.insertBefore(eventItem, eventsLog.firstChild);
        
        // Keep only last 50 events
        while (eventsLog.children.length > 50) {
            eventsLog.removeChild(eventsLog.lastChild);
        }
        
        // Highlight new event
        eventItem.classList.add('highlight');
        setTimeout(() => eventItem.classList.remove('highlight'), 2000);
    }

    getEventIcon(type) {
        switch(type) {
            case 'scaling': return 'arrow-left-right';
            case 'spot-interruption': return 'lightning-charge';
            case 'request-completed': return 'check-circle';
            case 'error': return 'exclamation-triangle';
            case 'warning': return 'exclamation-circle';
            default: return 'info-circle';
        }
    }

    clearEvents() {
        document.getElementById('eventsLog').innerHTML = 
            '<div class="event-item text-muted"><i class="bi bi-info-circle"></i> Events cleared</div>';
    }

    updateConnectionStatus(connected) {
        this.isConnected = connected;
        const statusElement = document.getElementById('connectionStatus');
        
        if (connected) {
            statusElement.className = 'badge bg-success';
            statusElement.innerHTML = '<i class="bi bi-wifi"></i> Connected';
        } else {
            statusElement.className = 'badge bg-danger';
            statusElement.innerHTML = '<i class="bi bi-wifi-off"></i> Disconnected';
        }
    }

    toggleTheme() {
        const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
        const newTheme = currentTheme === 'light' ? 'dark' : 'light';
        
        document.documentElement.setAttribute('data-theme', newTheme);
        
        const themeIcon = document.querySelector('#themeToggle i');
        themeIcon.className = newTheme === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
        
        // Save theme preference
        localStorage.setItem('theme', newTheme);
    }

    switchMetric(metric) {
        // Update button states
        document.querySelectorAll('[data-metric]').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.metric === metric);
        });
        
        // Update chart data based on selected metric
        // This would require fetching different metric data from the server
        this.addEvent(`Switched to ${metric} view`, 'info');
    }

    formatUptime(seconds) {
        if (seconds < 60) return `${Math.round(seconds)}s`;
        if (seconds < 3600) return `${Math.round(seconds / 60)}m`;
        if (seconds < 86400) return `${Math.round(seconds / 3600)}h`;
        return `${Math.round(seconds / 86400)}d`;
    }

    startPeriodicUpdates() {
        // Refresh dashboard every 10 seconds
        setInterval(() => {
            if (this.isConnected) {
                this.loadInitialData();
            }
        }, 10000);
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    // Load saved theme
    const savedTheme = localStorage.getItem('theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    
    const themeIcon = document.querySelector('#themeToggle i');
    if (themeIcon) {
        themeIcon.className = savedTheme === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
    }
    
    // Initialize dashboard
    window.dashboard = new CloudDashboard();
});