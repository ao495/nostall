# ===============================================
# Insight Feedback Pipeline (17th line)
# Steps:
#   1) insight_to_seed_converter
#   2) merge_seed_to_concepts
#   3) insight_law_candidate_builder
# ===============================================

param(
    [string]$InsightJson = "no_stall/research/insights.json",
    [string]$GeneratedInsightJson = "no_stall/research/insights_generated.json",
    [string]$SeedJsonl = "no_stall/research/seed_candidates.jsonl",
    [string]$SeedSummary = "no_stall/research/seed_candidates_summary.json",
    [string]$InsightConceptsJsonl = "no_stall/research/insight_concepts.jsonl",
    [string]$InsightConceptsSummary = "no_stall/research/insight_concepts_summary.json",
    [string]$ConceptUnitsJsonl = "no_stall/research/concept_units.jsonl",
    [string]$InsightLawJson = "no_stall/research/insight_law_candidates.json",
    [string]$InsightLawJsonl = "no_stall/research/insight_law_candidates.jsonl",
    [string]$InsightLawSummary = "no_stall/research/insight_law_candidates_summary.json",
    [switch]$Parallel,
    [int]$BatchSize = 200,
    [int]$MaxWorkers = 4
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Body
    )
    Write-Host "=== $Title ==="
    & $Body
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

if (Test-Path $GeneratedInsightJson) {
    Write-Host "[INFO] Using generated insight source: $GeneratedInsightJson"
    $InsightJson = $GeneratedInsightJson
}

Invoke-Step "InsightFeedback 1/3 Convert insight to seeds" {
    python -m no_stall_ai.no_stall.research.insight_to_seed_converter `
        --insight-json $InsightJson `
        --out-seeds-jsonl $SeedJsonl `
        --out-summary-json $SeedSummary
}

if ($Parallel) {
    Invoke-Step "InsightFeedback 2/3 Merge seeds to concepts (parallel)" {
        python -m no_stall_ai.no_stall.research.merge_seed_to_concepts_parallel `
            --seed-jsonl $SeedJsonl `
            --out-concepts-jsonl $InsightConceptsJsonl `
            --concept-units-jsonl $ConceptUnitsJsonl `
            --out-summary-json $InsightConceptsSummary `
            --batch-size $BatchSize `
            --max-workers $MaxWorkers
    }
} else {
    Invoke-Step "InsightFeedback 2/3 Merge seeds to concepts (serial)" {
        python -m no_stall_ai.no_stall.research.merge_seed_to_concepts `
            --seed-jsonl $SeedJsonl `
            --out-concepts-jsonl $InsightConceptsJsonl `
            --concept-units-jsonl $ConceptUnitsJsonl `
            --out-summary-json $InsightConceptsSummary
    }
}

Invoke-Step "InsightFeedback 3/3 Build insight law candidates" {
    python -m no_stall_ai.no_stall.research.insight_law_candidate_builder `
        --concept-jsonl $InsightConceptsJsonl `
        --out-json $InsightLawJson `
        --out-jsonl $InsightLawJsonl `
        --out-summary-json $InsightLawSummary
}

Write-Host "=== Insight Feedback Pipeline Finished ==="

