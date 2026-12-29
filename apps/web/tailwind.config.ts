import type { Config } from 'tailwindcss';

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#0B0F17',
        surface: '#111827',
        elevated: '#161F30',
        border: '#1E293B',
        accent: {
          DEFAULT: '#0EA5E9',
          hover: '#38BDF8',
        },
        risk: {
          safe: '#10B981',
          suspicious: '#F59E0B',
          malicious: '#EF4444',
          unknown: '#64748B',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
} satisfies Config;
