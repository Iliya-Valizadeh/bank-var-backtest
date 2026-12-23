# The AI agent that checks prices

The late dollar price made me ask who checks the data. So I built an agent that does. It is
a small Gemini model with six read-only tools. It picks what to look at, writes down what
it saw for each kind of error, and then files a report.

I planted errors in real price tables and scored it once on 48 cases it had never seen,
next to fixed rules on the same tables:

| | Errors found | False alarms | Clean tables left alone |
|---|---|---|---|
| AI agent | 27 of 35 | 1 | 12 of 13 |
| Fixed rules | 33 of 35 | 17 | 11 of 13 |

The rules catch more, but they also call normal days errors, most of all in March 2020.
The agent looks at the other series first and leaves those days alone. Its weak spot is a
single wrong price that comes straight back, where it found 1 of 7. Next I would let the
rules flag and the agent decide.

On the practice cases two changes took it from 10 to 14 of 15 errors. I made the
instructions clearer, and I made it write one line of evidence for each check before its
verdict.

The code is `src/bank_var/data_agent.py`, and `make agent` scores it again.
