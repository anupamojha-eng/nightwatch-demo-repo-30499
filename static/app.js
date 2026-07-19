const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const ws = new WebSocket(`${protocol}//${window.location.host}/ws`);

let appState = { trust: 0, alerts: [] };
let expandedCards = new Set();
let expandedObs = new Set();
window.isStalled = false;

ws.onmessage = async (event) => {
    const data = JSON.parse(event.data);
    if (data.type === 'sync') {
        await fetchState();
    }
};

async function fetchState() {
    try {
        const res = await fetch('/api/state');
        appState = await res.json();
        
        // Auto-expand any card that needs approval if it's not already tracked
        appState.alerts.forEach(a => {
            if (a.status === 'needs_approval' && !expandedCards.has(a.id) && !a._seen) {
                expandedCards.add(a.id);
                expandedObs.add(a.id); // Also expand its observability panel
                a._seen = true; 
            }
        });
        
        render();
    } catch (e) {
        console.error("Failed to fetch state", e);
    }
}

window.toggleCard = (id) => {
    if (expandedCards.has(id)) {
        expandedCards.delete(id);
    } else {
        expandedCards.add(id);
    }
    render();
};

window.toggleObs = (id) => {
    if (expandedObs.has(id)) {
        expandedObs.delete(id);
    } else {
        expandedObs.add(id);
    }
    render();
};

window.approveAction = async (alertId, action, isApproved) => {
    await fetch('/api/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ alert_id: alertId, action: action, approved: isApproved })
    });
};

document.getElementById('btn-feedback').addEventListener('click', async () => {
    await fetch('/api/trust', { method: 'POST' });
});

document.getElementById('btn-interrupt').addEventListener('click', async () => {
    const res = await fetch('/api/interrupt', { method: 'POST' });
    const data = await res.json();
    window.isStalled = data.is_stalled;
    const btn = document.getElementById('btn-interrupt');
    if (window.isStalled) {
        btn.innerText = "Clear Interrupt";
        btn.style.backgroundColor = "#ff9800"; // Orange color for stalled
        btn.style.borderColor = "#ff9800";
    } else {
        btn.innerText = "Interrupt & Take Handoff";
        btn.style.backgroundColor = ""; // Reset
        btn.style.borderColor = "";
    }
    
    // Disable or enable Praise button
    document.getElementById('btn-feedback').disabled = window.isStalled;
    render(); // Re-render to disable/enable other buttons
});

function render() {
    // 1. Render Trust
    const score = appState.trust;
    document.getElementById('trust-value').innerText = score;
    document.getElementById('trust-bar-fill').style.width = `${score}%`;

    // 2. Render Feed
    const feed = document.getElementById('feed');
    const obsFeed = document.getElementById('obs-feed');
    
    feed.innerHTML = '';
    obsFeed.innerHTML = '';
    
    appState.alerts.forEach(alert => {
        // Render Alert Card
        const card = document.createElement('div');
        card.className = 'alert-card';
        card.id = `alert-${alert.id}`;
        
        let statusHtml = '';
        if (alert.status === 'processing') {
            statusHtml = `<span class="status-indicator processing">⚙️ Processing...</span>`;
        } else if (alert.status === 'needs_approval') {
            statusHtml = `<span class="status-indicator urgent">🚨 Needs Approval</span>`;
        } else {
            statusHtml = `<span class="status-indicator resolved">✅ Resolved</span>`;
        }
        
        const isExpanded = expandedCards.has(alert.id);
        const detailsDisplay = isExpanded ? 'block' : 'none';
        
        // Logs
        const logsHtml = alert.logs.map(l => `<div class="log-line">> ${l}</div>`).join('');
        
        // Action Area
        let actionAreaHtml = '';
        if (alert.status === 'needs_approval') {
            const safeAction = (alert.action || 'Escalate to human').replace(/['"\n\r]/g, " ");
            const disabledAttr = window.isStalled ? 'disabled' : '';
            actionAreaHtml = `
                <button class="btn success glow-btn" onclick="approveAction('${alert.id}', '${safeAction}', true)" ${disabledAttr}>
                    ✅ Approve Resolution
                </button>
                <button class="btn danger" onclick="approveAction('${alert.id}', '${safeAction}', false)" ${disabledAttr}>
                    ❌ Reject Resolution
                </button>
            `;
        } else if (alert.status === 'resolved') {
            actionAreaHtml = `<div class="resolution-msg">🤖 ${alert.action}</div>`;
        }
        
        card.innerHTML = `
            <div class="alert-header" onclick="toggleCard('${alert.id}')">
                <div class="alert-title">
                    <span class="badge repo">${alert.repo}</span>
                    <span class="alert-summary">${alert.text.substring(0, 50)}...</span>
                </div>
                <div class="header-status">
                    ${statusHtml}
                </div>
            </div>
            <div class="alert-details" style="display: ${detailsDisplay};">
                <p class="full-alert-text">${alert.text}</p>
                <div class="log-stream">
                    ${logsHtml}
                </div>
                <div class="action-area">
                    ${actionAreaHtml}
                </div>
            </div>
        `;
        feed.appendChild(card);
        
        // Render Observability Panel if trace exists
        if (alert.trace && alert.trace.length > 0) {
            const obsPanel = document.createElement('div');
            obsPanel.className = 'alert-card';
            obsPanel.id = `obs-${alert.id}`;
            
            const model = alert.model || 'gemini-2.5-pro';
            const modelClass = model.includes('flash') ? 'model-flash' : 'model-pro';
            const modelIcon = model.includes('flash') ? '⚡' : '🧠';
            
            const baseToken = Math.floor(alert.tokens / alert.trace.length);
            let tokensRemaining = alert.tokens;
            
            const traceHtml = alert.trace.map((step, idx) => {
                let stepCost = 0;
                if (alert.tokens > 0) {
                    stepCost = (idx === alert.trace.length - 1) ? tokensRemaining : Math.max(0, baseToken + Math.floor(Math.random() * 20 - 10));
                }
                tokensRemaining -= stepCost;
                return `<div class="trace-step" style="display:flex; justify-content:space-between; align-items:flex-start; gap: 1rem;">
                    <div><span class="step-num">${idx+1}</span> ${step}</div>
                    <span class="token-badge" style="background: rgba(0,0,0,0.3); font-size: 0.7rem; flex-shrink: 0;">🪙 ${stepCost}</span>
                </div>`;
            }).join('');
            
            const isExpandedObs = expandedObs.has(alert.id);
            const obsDetailsDisplay = isExpandedObs ? 'block' : 'none';
            
            obsPanel.innerHTML = `
                <div class="alert-header" onclick="toggleObs('${alert.id}')" style="cursor: pointer; padding: 1.2rem;">
                    <div class="alert-title" style="flex: 1; min-width: 0;">
                        <span class="obs-title" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block;" title="${alert.text}">
                            ${alert.text.substring(0, 30)}...
                        </span>
                    </div>
                    <div class="header-status" style="display: flex; gap: 0.5rem; flex-shrink: 0; align-items: center; margin-left: 1rem;">
                        <span class="token-badge ${modelClass}">${modelIcon} ${model}</span>
                        <span class="token-badge">🪙 ${alert.tokens}</span>
                    </div>
                </div>
                <div class="alert-details" style="display: ${obsDetailsDisplay}; padding: 1rem;">
                    <div class="trace-container" style="background: transparent; padding: 0;">
                        ${traceHtml}
                    </div>
                </div>
            `;
            obsFeed.appendChild(obsPanel);
        }
    });
}

// Initial fetch on load
fetchState();
