Interactive procedures
----------------------

Run ``colosseum run examples/operator_prompt.py`` in a terminal. It asks for a
serial number and the text PASS. This example requires interactive stdin/TTY and
is deliberately excluded from unattended documentation checks.

Prompts block on stdin. A previous database cannot answer a prompt. Set
``timeout_s`` when an unattended wait must end; a timed-out prompt records
ERROR. ``prompt_choice`` accepts a closed set of answers.
