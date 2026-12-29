let isLoginMode = true;

async function syncExtensionAuth(token) {
    try {
        const config = await fetchApi('/auth/config');
        if (config.extension_id && typeof chrome !== 'undefined' && chrome.runtime) {
            chrome.runtime.sendMessage(config.extension_id, { type: 'SHA_LOGIN', token: token }, (response) => {
                if (chrome.runtime.lastError) {
                    console.warn('SHA Extension sync failed (is it installed?):', chrome.runtime.lastError.message);
                } else {
                    console.log('SHA Extension synced successfully:', response);
                }
            });
        } else {
            console.warn('SHA: No EXTENSION_ID configured or chrome.runtime not available.');
        }
    } catch (error) {
        console.warn('Failed to fetch extension config:', error);
    }
}


document.addEventListener('DOMContentLoaded', () => {
    // Check if already logged in — redirect to dashboard
    if (localStorage.getItem('access_token')) {
        const isDashPath = _IS_FILE_PROTOCOL ? '../dashboard/index.html' : '/dashboard/index.html';
        window.location.href = isDashPath;
        return;
    }

    const authForm = document.getElementById('authForm');
    const toggleModeBtn = document.getElementById('toggleModeBtn');
    const toggleModeText = document.getElementById('toggleModeText');
    const usernameField = document.getElementById('usernameField');
    const submitBtn = document.getElementById('submitBtn');
    const errorMessage = document.getElementById('errorMessage');
    const errorText = document.getElementById('errorText');

    toggleModeBtn.addEventListener('click', (e) => {
        e.preventDefault();
        isLoginMode = !isLoginMode;
        
        errorMessage.classList.add('hidden');
        
        if (isLoginMode) {
            usernameField.classList.add('hidden');
            submitBtn.textContent = 'Authenticate';
            toggleModeText.innerHTML = 'New operative? <a href="#" id="toggleModeBtn" class="text-blue-400 font-semibold hover:text-blue-300">Request Access</a>';
        } else {
            usernameField.classList.remove('hidden');
            submitBtn.textContent = 'Initialize Account';
            toggleModeText.innerHTML = 'Already registered? <a href="#" id="toggleModeBtn" class="text-blue-400 font-semibold hover:text-blue-300">Authenticate</a>';
        }
        
        // Re-attach listener after innerHTML swap
        document.getElementById('toggleModeBtn').addEventListener('click', toggleModeBtn.click);
    });

    authForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const email = document.getElementById('email').value;
        const password = document.getElementById('password').value;
        const username = document.getElementById('username').value;
        
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Processing...';
        errorMessage.classList.add('hidden');

        try {
            if (isLoginMode) {
                const data = await fetchApi('/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ email, password })
                });
                
                // Store token in localStorage for Authorization headers (dual-mode)
                if (data.access_token) {
                    localStorage.setItem('access_token', data.access_token);
                }
                localStorage.setItem('user', JSON.stringify(data.user));
                
                // Sync with extension
                await syncExtensionAuth(data.access_token);
                
                localStorage.removeItem('splashDone'); // Ensure splash plays on dashboard
                
                const dashPath = _IS_FILE_PROTOCOL ? '../dashboard/index.html' : '/dashboard/index.html';
                window.location.href = dashPath;
                
            } else {
                await fetchApi('/auth/register', {
                    method: 'POST',
                    body: JSON.stringify({ username, email, password })
                });
                
                // Auto login after register
                const loginData = await fetchApi('/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ email, password })
                });
                
                // localStorage.setItem removed; using HttpOnly cookies
                localStorage.setItem('user', JSON.stringify(loginData.user));
                
                // Sync with extension
                await syncExtensionAuth(loginData.access_token);
                
                localStorage.removeItem('splashDone'); // Ensure splash plays on dashboard
                
                window.location.href = '../dashboard/index.html';
            }
        } catch (error) {
            errorText.textContent = error.message;
            errorMessage.classList.remove('hidden');
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = isLoginMode ? 'Authenticate' : 'Initialize Account';
        }
    });
});

// Global callback for Google Identity Services
async function handleCredentialResponse(response) {
    const errorMessage = document.getElementById('errorMessage');
    const errorText = document.getElementById('errorText');
    
    try {
        const data = await fetchApi('/auth/google', {
            method: 'POST',
            body: JSON.stringify({ token: response.credential })
        });
        
        // Store token in localStorage for Authorization headers (dual-mode)
        if (data.access_token) {
            localStorage.setItem('access_token', data.access_token);
        }
        localStorage.setItem('user', JSON.stringify(data.user));
        
        // Sync with extension
        await syncExtensionAuth(data.access_token);
        
        localStorage.removeItem('splashDone'); // Ensure splash plays on dashboard
        
        window.location.href = '../dashboard/index.html';
        
    } catch (error) {
        errorText.textContent = 'Google Login Failed: ' + error.message;
        errorMessage.classList.remove('hidden');
    }
}
