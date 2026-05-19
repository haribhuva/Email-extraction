const runBtn = document.getElementById('run-btn');
const runHalfBtn = document.getElementById('run-half-btn');
const btnText = runBtn.querySelector('.btn-text');
const loader = runBtn.querySelector('.loader');
const halfBtnText = runHalfBtn.querySelector('.btn-text');
const halfLoader = runHalfBtn.querySelector('.loader');

const statusDot = document.getElementById('status-dot');
const statusText = document.getElementById('status-text');

const messageBoard = document.getElementById('message-board');
const messageText = document.getElementById('message-text');

let pollingInterval = null;

// Helper to update status UI
function updateStatus(status, message = null) {
    // Reset dot classes
    statusDot.className = 'dot';
    
    switch(status) {
        case 'Idle':
            statusDot.classList.add('idle');
            statusText.textContent = 'System Idle';
            setButtonState(false, 'Start Extraction', 'Re-Transform & Sync');
            break;
        case 'Running':
            statusDot.classList.add('running');
            statusText.textContent = 'Pipeline Running...';
            setButtonState(true, 'Extracting Data', 'Processing...');
            showMessage('The background worker is securely fetching and processing your emails. This might take a few minutes.', false);
            break;
        case 'Completed':
            statusDot.classList.add('completed');
            statusText.textContent = 'Extraction Complete';
            setButtonState(false, 'Run Again', 'Re-Transform & Sync');
            showMessage('Successfully processed and synced all emails to Google Sheets!', false);
            break;
        case 'Failed':
            statusDot.classList.add('failed');
            statusText.textContent = 'Extraction Failed';
            setButtonState(false, 'Retry Extraction', 'Re-Transform & Sync');
            showMessage(message || 'An unknown error occurred.', true);
            break;
    }
}

function setButtonState(disabled, text, halfText) {
    runBtn.disabled = disabled;
    runHalfBtn.disabled = disabled;
    btnText.textContent = text;
    halfBtnText.textContent = halfText || 'Re-Transform & Sync';
    if(disabled) {
        btnText.classList.add('hidden');
        loader.classList.remove('hidden');
        halfBtnText.classList.add('hidden');
        halfLoader.classList.remove('hidden');
    } else {
        btnText.classList.remove('hidden');
        loader.classList.add('hidden');
        halfBtnText.classList.remove('hidden');
        halfLoader.classList.add('hidden');
    }
}

function showMessage(text, isError) {
    messageBoard.classList.remove('hidden', 'error');
    if (isError) {
        messageBoard.classList.add('error');
    }
    messageText.textContent = text;
}

// Start polling API
function startPolling() {
    if (pollingInterval) return;
    
    pollingInterval = setInterval(async () => {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();
            
            updateStatus(data.last_run_status, data.error_message);
            
            if (!data.is_running && data.last_run_status !== 'Idle') {
                clearInterval(pollingInterval);
                pollingInterval = null;
            }
        } catch (e) {
            console.error("Polling error", e);
        }
    }, 2000);
}

// Check initial status on load
async function checkInitialStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        if (data.is_running) {
            updateStatus('Running');
            startPolling();
        } else {
            updateStatus(data.last_run_status, data.error_message);
        }
    } catch (e) {
        updateStatus('Failed', 'Could not connect to the API server.');
    }
}

// Trigger Full Pipeline
runBtn.addEventListener('click', async () => {
    try {
        updateStatus('Running');
        const res = await fetch('/api/run-pipeline', { method: 'POST' });
        const data = await res.json();
        
        if (data.status === 'success') {
            startPolling();
        } else {
            updateStatus('Failed', data.message);
        }
    } catch (e) {
        updateStatus('Failed', 'Failed to trigger the pipeline endpoint.');
    }
});

// Trigger Half Pipeline (Re-Transform & Sync)
runHalfBtn.addEventListener('click', async () => {
    try {
        updateStatus('Running');
        const res = await fetch('/api/run-half-pipeline', { method: 'POST' });
        const data = await res.json();
        
        if (data.status === 'success') {
            startPolling();
        } else {
            updateStatus('Failed', data.message);
        }
    } catch (e) {
        updateStatus('Failed', 'Failed to trigger the half pipeline endpoint.');
    }
});

// Initialize
checkInitialStatus();
