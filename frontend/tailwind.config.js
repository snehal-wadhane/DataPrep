/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        teal:    { DEFAULT: '#00d4aa', 50: '#e6fff9', 100: '#b3ffee', 500: '#00d4aa', 600: '#00b892', 700: '#009878' },
        gold:    { DEFAULT: '#f5c842', 500: '#f5c842', 600: '#d4a820' },
        azure:   { DEFAULT: '#4f9cf9', 500: '#4f9cf9', 600: '#2d7ee0' },
        crimson: { DEFAULT: '#ff5c5c', 500: '#ff5c5c', 600: '#e03f3f' },
        ink: {
          50:  '#f0f1f4',
          100: '#d4d6dd',
          200: '#9ea3b0',
          300: '#6b7280',
          400: '#4b5563',
          500: '#374151',
          600: '#1f2535',
          700: '#171923',
          800: '#0e0f14',
          900: '#080910',
        },
      },
      fontFamily: {
        display: ['"DM Serif Display"', 'Georgia', 'serif'],
        sans:    ['Nunito', 'system-ui', 'sans-serif'],
        mono:    ['"JetBrains Mono"', 'Consolas', 'monospace'],
      },
      borderRadius: {
        sm: '2px',
        DEFAULT: '4px',
        md: '4px',
        lg: '6px',
      },
      animation: {
        'fade-in':    'fadeIn 0.2s ease-in-out',
        'slide-in':   'slideIn 0.2s ease-out',
        'pulse-slow': 'pulse 3s ease-in-out infinite',
      },
      keyframes: {
        fadeIn:  { from: { opacity: '0' }, to: { opacity: '1' } },
        slideIn: { from: { transform: 'translateX(-8px)', opacity: '0' }, to: { transform: 'translateX(0)', opacity: '1' } },
      },
    },
  },
  plugins: [],
}
