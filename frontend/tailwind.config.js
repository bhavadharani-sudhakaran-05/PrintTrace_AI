/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif']
      },
      colors: {
        sidebar: {
          DEFAULT: '#1B193F',
          deep: '#141232',
          hover: '#2A265E',
          active: '#6D3AED'
        },
        brand: {
          purple: '#7344EC',
          indigo: '#5A32D6',
          lavender: '#A78BFA'
        }
      },
      boxShadow: {
        card: '0 4px 20px -2px rgba(27, 25, 63, 0.06), 0 1px 4px -1px rgba(27, 25, 63, 0.04)'
      }
    }
  },
  plugins: []
};
