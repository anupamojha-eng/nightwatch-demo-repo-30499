const fs = require('fs');
const state = JSON.parse(fs.readFileSync('state_current.json'));

let expandedCards = new Set();
let expandedObs = new Set();

try {
    state.alerts.forEach(alert => {
        // card
        let statusHtml = '';
        if (alert.status === 'processing') statusHtml = `processing`;
        else if (alert.status === 'needs_approval') statusHtml = `urgent`;
        else statusHtml = `resolved`;
        
        const isExpanded = expandedCards.has(alert.id);
        const detailsDisplay = isExpanded ? 'block' : 'none';
        
        const logsHtml = alert.logs.map(l => l).join('');
        
        let actionAreaHtml = '';
        if (alert.status === 'needs_approval') {
            const safeAction = (alert.action || 'Escalate to human').replace(/['"\n\r]/g, " ");
            actionAreaHtml = `btn`;
        } else if (alert.status === 'resolved') {
            actionAreaHtml = `msg`;
        }
        
        let cardHtml = `...`; // mock
        
        if (alert.trace && alert.trace.length > 0) {
            const model = alert.model || 'gemini-2.5-pro';
            const modelClass = model.includes('flash') ? 'model-flash' : 'model-pro';
            const modelIcon = model.includes('flash') ? '⚡' : '🧠';
            
            const baseToken = Math.floor(alert.tokens / alert.trace.length);
            let tokensRemaining = alert.tokens;
            
            const traceHtml = alert.trace.map((step, idx) => {
                let stepCost = (idx === alert.trace.length - 1) ? tokensRemaining : (baseToken + Math.floor(Math.random() * 20 - 10));
                tokensRemaining -= stepCost;
                return `step`;
            }).join('');
            
            const isExpandedObs = expandedObs.has(alert.id);
            const obsDetailsDisplay = isExpandedObs ? 'block' : 'none';
            
            let obsHtml = `...`; // mock
        }
    });
    console.log("SUCCESS! No crashes.");
} catch (e) {
    console.error("CRASH!!", e);
}
