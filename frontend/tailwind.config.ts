import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#f4f7fb',
        surface: '#ffffff',
        surface2: '#f1f5f9',
        borderc: '#e2e8f0',
        textc: '#0f172a',
        mutedc: '#64748b',
        accent: '#2563eb',
        amberc: '#d97706',
        okc: '#16a34a',
        badc: '#dc2626',
        navy: '#182234',
      },
      fontFamily: {
        sans: ['"Bricolage Grotesque"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};

export default config;
