# Optional AI generation

The [local demo and verification commands](../README.md) need no API account. Use only synthetic requests in AI mode. Each generation sends the complete current request to OpenAI and can incur charges. Earlier revisions stay in the local session.

## Configure one terminal session

The app reads `OPENAI_MODEL` and `OPENAI_API_KEY` from the server process. The [example configuration](../.env.example) is a reference. The application does not load a file automatically. Keep credentials out of project files, requests, screenshots and shell history.

With the project environment activated, run this block in macOS zsh. It prompts without echoing input and limits the key to a subshell and its child processes. Stop the server with Ctrl+C.

```zsh
(
  set +x
  set +v
  unset OPENAI_API_KEY
  export OPENAI_MODEL=gpt-5.4-mini
  IFS= read -rs 'OPENAI_API_KEY?Personal API key: ' </dev/tty || exit 1
  print
  [[ -n "$OPENAI_API_KEY" ]] || exit 1
  export OPENAI_API_KEY
  python -m streamlit run app.py
)
```

The editor starts in demo mode. Select **AI-assisted · OpenAI** and generate only when ready to send the request. The [adapter](../planreview/provider.py) uses a single Responses API call with a strict JSON schema, `store=false`, no tools and a 3,000-token output cap. It checks the returned model identifier and accepts one completed text result. Errors, refusals and malformed responses stop generation. There is no automatic retry or template fallback. A structurally valid response still goes through local review.

## Optional paid evaluation

For a deliberate run, replace only the Streamlit launch line inside the subshell above with the lines below. Review the [original](../evaluation/live.py) or [supplementary](../evaluation/supplementary.py) prompts first. Each invocation sends up to five requests. Running both suites separately can send ten.

```zsh
umask 077
mkdir -p .tmp || exit 1
run_dir=$(mktemp -d .tmp/run.XXXXXXXX) || exit 1
print "Local results in $run_dir"
python -m evaluation.live --live --suite original --evidence "$run_dir/review.jsonl" > "$run_dir/summary.jsonl"
```

For the other suite, change `--suite original` to `--suite supplementary` and repeat the whole subshell with a fresh output directory. The runner requires the exact `--live` flag and the configured model alias. It stops on provider errors and continues on scoring mismatches. A nonzero exit can indicate either. Inspect the saved records before considering another paid request.

- The summary contains model, usage when available, timing, expected and recorded states, both agreement flags and restored constraints.
- The review file includes the request, reconciled proposal, findings and history. The runner writes unapproved text for inspection. It never approves, exports or executes the proposal.
- Keep both files private. Avoid recording real data even when storage is disabled on the request. Removing the key from a shell does not revoke it at the provider.

Use the [evaluation methodology](evaluation.md) to interpret results. Check the contents of assumptions and tests even when both scores match.
