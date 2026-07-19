const fs = require('fs');
const state = JSON.parse(fs.readFileSync('state.json'));

let html = '';
state.alerts.forEach(alert => {
    try {
        const safeAction = (alert.action || 'Escalate to human').replace(/['"\n\r]/g, " ");
        const logsHtml = alert.logs.map(l => `<div class="log-line">> ${l}</div>`).join('');
        html += safeAction;
    } catch (e) {
        console.error("Crash on alert", alert.id, e);
    }
});
console.log("Done. Html len:", html.length);
