import re

file_path = 'frontend_legacy/enterprise/index.html'
with open(file_path, 'r', encoding='utf-8') as f:
    html = f.read()

# 1. Add Toast Container to the body
toast_html = '''
    <!-- Toast Notification Container -->
    <div id="toastContainer" class="fixed bottom-6 right-6 z-50 flex flex-col gap-3"></div>
'''
if 'id="toastContainer"' not in html:
    html = html.replace('</body>', toast_html + '\n</body>')

# 2. Replace alert() in JS with showToast()
js_toast_func = '''
        function showToast(message, type = 'success') {
            const container = document.getElementById('toastContainer');
            if (!container) return;
            const toast = document.createElement('div');
            
            const bgColor = type === 'error' ? 'bg-red-500/10' : (type === 'warning' ? 'bg-yellow-500/10' : 'bg-green-500/10');
            const borderColor = type === 'error' ? 'border-red-500/20' : (type === 'warning' ? 'border-yellow-500/20' : 'border-green-500/20');
            const textColor = type === 'error' ? 'text-red-400' : (type === 'warning' ? 'text-yellow-400' : 'text-green-400');
            const icon = type === 'error' ? 'fa-circle-xmark' : (type === 'warning' ? 'fa-triangle-exclamation' : 'fa-circle-check');

            toast.className = `flex items-center gap-3 px-5 py-3 rounded-xl border ${bgColor} ${borderColor} ${textColor} backdrop-blur-md shadow-lg shadow-black/50 transform translate-y-10 opacity-0 transition-all duration-300`;
            toast.innerHTML = `<i class="fa-solid ${icon} text-lg"></i><span class="text-sm font-medium text-white">${message}</span>`;
            
            container.appendChild(toast);
            
            // Animate in
            setTimeout(() => { toast.classList.remove('translate-y-10', 'opacity-0'); }, 10);
            
            // Animate out and remove
            setTimeout(() => {
                toast.classList.add('translate-y-10', 'opacity-0');
                setTimeout(() => toast.remove(), 300);
            }, 4000);
        }
        
        async function simulateVictim(campaignId) {
            try {
                const token = localStorage.getItem('access_token');
                const res = await fetch(`${API_V1}/enterprise/simulations/${campaignId}/demo-token`, {
                    headers: { Authorization: `Bearer ${token}` }
                });
                if (!res.ok) throw new Error("Could not fetch demo token");
                const data = await res.json();
                
                showToast("Simulating victim click... opening phishing page", "warning");
                
                // Open click tracking URL in new tab
                setTimeout(() => {
                    window.open(`${API_V1}/enterprise/simulations/track/click/${data.token}`, '_blank');
                    // Refresh data after a few seconds
                    setTimeout(() => { loadCampaigns(); loadStats(); }, 2000);
                }, 1000);
                
            } catch (e) {
                showToast(e.message, "error");
            }
        }
'''

if 'function showToast' not in html:
    html = html.replace("const API_V1 = _API_HOST + '/api/v1';", "const API_V1 = _API_HOST + '/api/v1';\n" + js_toast_func)

# Replace alerts
html = html.replace("alert('Please fill in campaign name and at least one target email.')", "showToast('Please fill in campaign name and at least one target email.', 'error')")
html = html.replace("alert('Failed to launch campaign: ' + e.message)", "showToast('Failed to launch campaign: ' + e.message, 'error')")
html = html.replace("alert('Name and URL are required.')", "showToast('Name and URL are required.', 'error')")
html = html.replace("alert('Failed to save webhook: ' + e.message)", "showToast('Failed to save webhook: ' + e.message, 'error')")
html = html.replace("alert(`Failed to start OAuth flow: ${e.message}`)", "showToast(`Failed to start OAuth flow: ${e.message}`, 'error')")
html = html.replace("alert('Successfully connected to the inbox provider!')", "showToast('Successfully connected to the inbox provider!', 'success')")
html = html.replace("alert('Failed to connect to the inbox provider. Check server logs.')", "showToast('Failed to connect to the inbox provider.', 'error')")

# 3. Add the Simulate button to the campaign row
old_campaign_row = '<span class="text-xs px-2.5 py-1 rounded-full ${'
new_campaign_row = '<button onclick="simulateVictim(${c.id})" class="mr-4 text-xs bg-blue-600/20 hover:bg-blue-600/40 text-blue-400 border border-blue-500/30 px-3 py-1.5 rounded-lg transition-colors flex items-center gap-1" title="Demo Mode: Simulate Victim Click"><i class="fa-solid fa-bullseye"></i> Demo Target</button>\n                            <span class="text-xs px-2.5 py-1 rounded-full ${'
if 'simulateVictim(${c.id})' not in html:
    html = html.replace(old_campaign_row, new_campaign_row)

# 4. In launchCampaign, show success toast
if "document.getElementById('campaignTargets').value = '';" in html and "showToast('Campaign launched successfully" not in html:
    html = html.replace(
        "document.getElementById('campaignTargets').value = '';",
        "document.getElementById('campaignTargets').value = '';\n                showToast('Campaign launched successfully!', 'success');"
    )

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(html)
print("Frontend updated with Toast notifications and Demo Target button.")
