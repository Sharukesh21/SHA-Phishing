document.addEventListener('DOMContentLoaded', () => {
    // Auth Check
    const token = localStorage.getItem('access_token');
    const user = JSON.parse(localStorage.getItem('user'));
    
    if (!token) {
        window.location.href = '../login/index.html';
        return;
    }

    if (user) {
        document.getElementById('navUsername').textContent = user.username;
    }

    // Logout
    document.getElementById('logoutBtn').addEventListener('click', () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        window.location.href = '../login/index.html';
    });

    // CSV Download
    const downloadCsvBtn = document.getElementById('downloadCsvBtn');
    if (downloadCsvBtn) {
        downloadCsvBtn.addEventListener('click', async () => {
            
            const originalHtml = downloadCsvBtn.innerHTML;
            downloadCsvBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin mr-2"></i> Generating...';
            downloadCsvBtn.disabled = true;
            
            try {
                // We use standard fetch instead of fetchApi because we need a Blob (file download), not JSON
                const response = await fetch('/api/reports/csv', {
            credentials: "include",
                    method: 'GET',
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
                
                if (!response.ok) {
                    throw new Error('Failed to generate report');
                }
                
                const blob = await response.blob();
                const downloadUrl = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = downloadUrl;
                a.download = 'sha_scan_report.csv';
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(downloadUrl);
                
            } catch (error) {
                alert('Download failed: ' + error.message);
            } finally {
                downloadCsvBtn.innerHTML = originalHtml;
                downloadCsvBtn.disabled = false;
            }
        });
    }
});
