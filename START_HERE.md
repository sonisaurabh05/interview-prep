# Start here

1. Run `bash run_both.sh`. On Windows, run `run_backend.bat` and `run_frontend.bat` in separate terminals.
2. Open http://localhost:5173.
3. Create an account with any name, email and password of 8 or more characters.
4. For the AI features, add a free Gemini key: see "Switch on AI" in [README.md](README.md). Do this before your presentation.

## Demo flow for your presentation

1. **Landing page**: what the product does, and what it does not claim.
2. **Sign up**.
3. **AI interview**: choose a role, type, difficulty and 3 questions. Give a partly wrong answer, so the follow-up and feedback have something to show.
4. **Result**: accuracy, missing concepts, a stronger answer and the final report.
5. **Question bank interview**: show how fixed rules differ from AI. Record an answer and play it back.
6. **Resume**: upload a PDF with a job description. Compare the rule-based checks with the AI assessment.
7. **Analytics**: switch between AI and question bank interviews.
8. **Settings**: AI usage and dark mode.

The free quota can run out and the AI service can be slow. Finish one AI interview beforehand, so you have a result to show.

## Points to highlight

- Full stack: React, FastAPI, SQLAlchemy, with database migrations and automated tests
- Secure sign-in: bcrypt, JWT with refresh tokens, rate limiting, private data per user
- Real AI, handled safely: the key stays on the server, replies are checked, and a failure never becomes a made-up score
- Honest scoring: AI judgement and fixed rules are labelled and never mixed
- Replaceable AI: Gemini is active. OpenAI and Claude are written but switched off, and have never been tried for real.

Asked what is AI? AI interviews, their feedback and reports, and the resume assessment. The question bank scores, resume
score and 7-day plan follow fixed rules. Voice is not transcribed or analysed.

## Troubleshooting

- **"We can't reach the server"**: check that the backend is running on port 8000.
- **"AI is not set up"**: add the key, then restart. `python check_ai.py` in `backend` tells you what is wrong.
- **"The AI service refused this server's key"**: the key is wrong or was deleted. If you just changed it in `backend/.env`,
  restart the app: the key is only read when the app starts.
- **"Today's free AI quota is used up"**: wait for the reset, or use the question bank.
- **Port already in use**: find the program with `lsof -i :8000` (or `:5173`) and stop it.
- **Resume rejected**: use a text-based PDF or DOCX under 5 MB, not a scan.
