export const API_ENDPOINTS = {
  auth: {
    config: '/auth/config',
    login: '/auth/login',
    register: '/auth/register',
    google: '/auth/google',
    me: '/auth/me',
    profile: '/auth/profile',
    password: '/auth/password',
  },
  scan: {
    url: '/scan/url',
    email: '/scan/email',
    result: (jobId: string) => `/scan/result/${jobId}`,
  },
  reports: {
    stats: '/reports/stats',
    timeline: '/reports/timeline',
    distribution: '/reports/distribution',
    history: '/reports/history',
    csv: '/reports/csv',
    ready: '/reports/ready',
    health: '/reports/health',
  },
  v1: {
    billingCheckout: '/billing/checkout',
    simulations: '/enterprise/simulations',
    webhooks: '/enterprise/webhooks',
    siemWebhooks: '/enterprise/siem/webhooks',
    inbox: '/enterprise/inbox',
    inboxOAuthLogin: (provider: string) => `/enterprise/inbox/oauth/login?provider=${provider}`,
  },
} as const;
