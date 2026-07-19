const fs = require('fs');
const state = JSON.parse(fs.readFileSync('state_current.json'));
let html = '';
state.alerts.forEach(alert => {
    let statusHtml = '';
    if (alert.status === 'processing') statusHtml = `<span class="status-indicator processing">Processing...</span>`;
    else if (alert.status === 'needs_approval') statusHtml = `<span class="status-indicator urgent">Needs Approval</span>`;
    else statusHtml = `<span class="status-indicator resolved">Resolved</span>`;
    
    const logsHtml = alert.logs.map(l => `<div class="log-line">> ${l}</div>`).join('');
    
    let actionAreaHtml = '';
    if (alert.status === 'needs_approval') {
        const safeAction = (alert.action || 'Escalate to human').replace(/['"\n\r]/g, " ");
        actionAreaHtml = `<button>Approve</button>`;
    } else if (alert.status === 'resolved') {
        actionAreaHtml = `<div class="resolution-msg">🤖 ${alert.action}</div>`;
    }
    
    html += `
        <div class="alert-header">
            <div class="alert-title">
                <span class="badge repo">${alert.repo}</span>
                <span class="alert-summary">${alert.text.substring(0, 50)}...</span>
            </div>
            <div class="header-status">${statusHtml}</div>
        </div>
        <div class="alert-details">
            <p class="full-alert-text">${alert.text}</p>
            <div class="log-stream">${logsHtml}</div>
            <div class="action-area">${actionAreaHtml}</div>
        </div>
    `;
});
console.log(html.substring(0, 500));
