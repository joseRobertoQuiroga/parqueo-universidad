/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: '#00694c',
          dark: '#00513a',
          light: '#86f8c9',
        },
        secondary: '#0060a8',
        background: '#fcf9f3',
        surface: {
          DEFAULT: '#ffffff',
          variant: '#e5e2dd',
          container: '#f1ede8',
        },
        'spot-free': '#22C55E',
        'spot-occupied': '#EF4444',
        'spot-reserved': '#3B82F6',
        'on-background': '#1c1c19',
      },
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        headline: ['DM Sans', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
