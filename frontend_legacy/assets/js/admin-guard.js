/**
 * admin-guard.js — Restricts access to admin/enterprise pages.
 * Admin status is determined by the `is_admin` flag returned from the
 * backend /api/auth/me endpoint and stored in localStorage user object.
 * There is NO hardcoded admin email in this file.
 *
 * Include this on: enterprise/index.html, admin/index.html
 * Must be included AFTER guard.js (which handles the token check).
 */
(function () {
    function redirectToDashboard() {
        const depth = window.location.pathname.split('/').filter(Boolean).length;
        const dashPath = '../'.repeat(depth) + 'dashboard/index.html';
        window.location.replace(dashPath);
    }

    try {
        const user = JSON.parse(localStorage.getItem('user') || '{}');

        // is_admin is set by the backend auth response — never derived from email string
        const isAdmin = user.is_admin === true || user.role === 'super_admin';

        if (!isAdmin) {
            // Not admin — redirect immediately before page renders
            redirectToDashboard();
            return;
        }
    } catch (e) {
        // Corrupt storage — redirect to be safe
        redirectToDashboard();
    }
})();
