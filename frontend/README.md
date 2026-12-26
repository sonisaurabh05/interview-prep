# Frontend

React 18, React Router, Tailwind CSS and Vite.

```bash
npm install
npm run dev      # http://localhost:5173, forwards /api to http://127.0.0.1:8000
npm test         # unit tests
npm run lint
npm run build    # output in dist/
```

Settings are optional: see `.env.example`. In production, serve `dist/` with a fallback to `index.html`,
and either serve the API from the same origin or set `VITE_API_BASE_URL` before building.

- **Design tokens** are CSS variables in `src/index.css`, for light and dark. Tailwind only offers these colours.
- **Shared components** are in `src/components/ui.jsx`.
- **API calls** go through `src/services/api.js`. Tokens and errors are handled in `http.js`.
- **AI requests** go to our own backend, which holds the key. Never add a key here: everything in `VITE_...` is public.
- **Voice** is behind two interfaces in `src/services/speech.js`. `textToSpeech` uses the browser's voices.
  `speechToText` is not implemented.
