/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#070b14',
        surface: '#0e1627',
        elevated: '#141f35',
        line: '#1f2d47',
        'line-strong': '#2d4063',
        risk: {
          high: '#ef4444',
          monitor: '#f59e0b',
          low: '#10b981',
        },
        bank: {
          indus: '#38bdf8',
          sovrn: '#818cf8',
          kavri: '#2dd4bf',
          arav: '#94a3b8',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
}
