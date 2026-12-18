/**
 * guard.js — Auth guard + role-aware sidebar for ALL protected dashboard pages.
 *
 * Rules:
 *   - is_admin: true   → System Admin  → All nav visible, full access
 *   - pro / enterprise → paid user     → Enterprise Hub visible & clickable
 *   - free (default)   → locked        → Enterprise Hub shown LOCKED (→ billing)
 *   - Admin Panel      → hidden for all non-admins (no lock, just gone)
 *
 * Admin status is determined exclusively by the `is_admin` flag from the
 * backend /api/auth/me response. There is NO hardcoded admin email in this file.
 *
 * Runs synchronously in <head> so no flash.
 */
(function () {
    // ── 1. Auth check ───────────────────────────────────────────────────────
    const token = localStorage.getItem('access_token');
    if (!token) {
        const isFile = window.location.protocol === 'file:';
        const depth = window.location.pathname.split('/').filter(Boolean).length;
        const loginPath = isFile
            ? '../'.repeat(Math.max(1, depth - 1)) + 'login/index.html'
            : '/login/index.html';
        window.location.replace(loginPath);
        return;
    }

    // ── 2. Read user from storage synchronously ─────────────────────────────
    // is_admin is set by the backend — not derived from any hardcoded email string
    let user = {}, isAdmin = false, tier = 'free';
    try {
        user    = JSON.parse(localStorage.getItem('user') || '{}');
        isAdmin = user.is_admin === true || user.role === 'super_admin';
        tier    = (user.tier || 'free').toLowerCase();
    } catch (e) {}

    const isPaid = isAdmin || tier === 'pro' || tier === 'enterprise';

    // ── 3. Inject CSS in <head> before body renders ─────────────────────────
    // Always hide Admin Panel link for non-admins — no lock, just hidden
    if (!isAdmin) {
        const style = document.createElement('style');
        style.textContent = 'a[href*="/admin/"] { display: none !important; }';
        (document.head || document.documentElement).appendChild(style);
    }

    // ── 4. DOM-ready: update role label + Enterprise Hub state ─────────────
    document.addEventListener('DOMContentLoaded', function () {

        // Role label
        const roleEl = document.getElementById('sidebarRoleLabel');
        if (roleEl) {
            if (isAdmin)            roleEl.textContent = 'System Admin';
            else if (tier === 'enterprise') roleEl.textContent = 'Enterprise Plan';
            else if (tier === 'pro')        roleEl.textContent = 'Pro Plan';
            else                            roleEl.textContent = 'Free Plan';
        }

        // Username
        const nameEl = document.getElementById('navUsername');
        if (nameEl) {
            const name = user.username || user.email || 'User';
            nameEl.textContent = name.toUpperCase();
            const avatar = document.querySelector('.w-8.h-8.rounded-full.bg-blue-600\\/20');
            if (avatar) avatar.textContent = name.charAt(0).toUpperCase();
        }

        // Enterprise Hub link
        const entLink = document.getElementById('enterpriseHubLink');
        if (entLink) {
            if (!isPaid) {
                // ── Locked state ──────────────────────────────────────────
                // Redirect to billing instead of enterprise page
                entLink.removeAttribute('href');
                entLink.style.cursor = 'pointer';
                entLink.style.opacity = '0.45';
                entLink.title = 'Upgrade to Pro or Enterprise to unlock';

                // Replace "Pro" badge with a lock icon
                const badge = entLink.querySelector('span.ml-auto');
                if (badge) {
                    badge.innerHTML = '<i class="fa-solid fa-lock text-[9px]"></i>';
                    badge.className = 'ml-auto text-[10px] bg-red-500/10 text-red-400 border border-red-500/20 px-1.5 py-0.5 rounded-full flex items-center gap-1';
                }

                // Click → billing page
                entLink.addEventListener('click', function (e) {
                    e.preventDefault();
                    window.location.href = '../billing/index.html';
                });
            }
            // Paid / admin → link is already correct, no changes needed
        }

        // Logout button
        const logoutBtn = document.getElementById('logoutBtn');
        if (logoutBtn) {
            logoutBtn.addEventListener('click', async function () {
                try {
                    const config = await fetchApi('/auth/config');
                    if (config.extension_id && typeof chrome !== 'undefined' && chrome.runtime) {
                        chrome.runtime.sendMessage(config.extension_id, { type: 'SHA_LOGOUT' });
                    }
                } catch (e) {}
                localStorage.removeItem('access_token');
                localStorage.removeItem('user');
                const isFile = window.location.protocol === 'file:';
                window.location.href = isFile ? '../login/index.html' : '/login/index.html';
            });
        }

        // Billing redirect for locked Enterprise Hub
        const entLink = document.getElementById('enterpriseHubLink');
        if (entLink && !isPaid) {
            entLink.addEventListener('click', function (e) {
                e.preventDefault();
                const isFile = window.location.protocol === 'file:';
                window.location.href = isFile ? '../billing/index.html' : '/billing/index.html';
            });
        }
    });
})();
