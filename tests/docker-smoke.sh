#!/usr/bin/env bash
# Two trusted fixtures only. Use Harbor's separate verifier for agent submissions.
set -euo pipefail
task="$PWD/tasks/ibex-fetch-fifo"
for kind in starter oracle; do
  id=$(docker create --network none --memory=1g --cpus=1 -e KIND="$kind" ibex-bench sh -ec '
    expected=0
    if [ "$KIND" = oracle ]; then
      sh /solution/solve.sh
      rm -r /solution
      expected=1
    fi
    sh /tests/test.sh
    test "$(cat /logs/verifier/reward.txt)" = "$expected"
  ')
  trap 'docker rm -f "$id" >/dev/null' EXIT
  docker cp "$task/tests" "$id:/tests"
  if [ "$kind" = oracle ]; then docker cp "$task/solution" "$id:/solution"; fi
  docker start -a "$id"
  test "$(docker inspect -f '{{.State.ExitCode}}' "$id")" = 0
  docker rm "$id" >/dev/null
  trap - EXIT
done
