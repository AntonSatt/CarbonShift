#!/usr/bin/env bash
set -euo pipefail

COMMENT_MARKER="<!-- carbonshift-report -->"
OUTPUT_FILE=$(mktemp)
EXIT_CODE=0

# Build threshold argument
THRESHOLD=()
if [ -n "${INPUT_BUDGET:-}" ]; then
    THRESHOLD=(--threshold "${INPUT_BUDGET}")
fi

# Diff mode: both before and after provided
if [ -n "${INPUT_BEFORE:-}" ] && [ -n "${INPUT_AFTER:-}" ]; then
    echo "Running CarbonShift diff..."
    carbonshift diff \
        --before "${INPUT_BEFORE}" \
        --after "${INPUT_AFTER}" \
        --format markdown \
        "${THRESHOLD[@]}" \
        > "${OUTPUT_FILE}" || EXIT_CODE=$?

    # Extract delta from JSON for output
    DELTA=$(carbonshift diff \
        --before "${INPUT_BEFORE}" \
        --after "${INPUT_AFTER}" \
        --format json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['delta_kg'])" || echo "")
    echo "diff_carbon_kg=${DELTA}" >> "${GITHUB_OUTPUT}"

# Scan mode: one plan
elif [ -n "${INPUT_PLAN:-}" ]; then
    echo "Running CarbonShift scan..."
    carbonshift scan \
        --terraform "${INPUT_PLAN}" \
        --format markdown \
        "${THRESHOLD[@]}" \
        > "${OUTPUT_FILE}" || EXIT_CODE=$?

    # Extract total from JSON for output
    TOTAL=$(carbonshift scan \
        --terraform "${INPUT_PLAN}" \
        --format json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['total_carbon_kg_per_month'])" || echo "")
    echo "total_carbon_kg=${TOTAL}" >> "${GITHUB_OUTPUT}"

else
    echo "::error::No input provided. Set plan, or both terraform_json_before and terraform_json_after."
    exit 1
fi

# Post or update PR comment
if [ "${INPUT_COMMENT:-true}" = "true" ] && [ -n "${GITHUB_EVENT_NAME:-}" ] && [ "${GITHUB_EVENT_NAME}" = "pull_request" ]; then
    REPO="${GITHUB_REPOSITORY}"
    PR_NUMBER=$(jq .pull_request.number "${GITHUB_EVENT_PATH}")

    BODY="${COMMENT_MARKER}
$(cat "${OUTPUT_FILE}")"

    # Find existing comment
    EXISTING_ID=$(gh api "repos/${REPO}/issues/${PR_NUMBER}/comments" \
        --jq ".[] | select(.body | startswith(\"${COMMENT_MARKER}\")) | .id" \
        2>/dev/null | head -1 || echo "")

    if [ -n "${EXISTING_ID}" ]; then
        gh api "repos/${REPO}/issues/comments/${EXISTING_ID}" \
            -X PATCH \
            -f body="${BODY}" \
            --silent
        echo "Updated existing PR comment."
    else
        gh api "repos/${REPO}/issues/${PR_NUMBER}/comments" \
            -f body="${BODY}" \
            --silent
        echo "Posted PR comment."
    fi
fi

tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}" < "${OUTPUT_FILE}"
rm -f "${OUTPUT_FILE}"
exit ${EXIT_CODE}
