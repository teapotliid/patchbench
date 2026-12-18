// Primary risk category taxonomy, rebuttal metrics, and per-task mapping from case_metadata.json.
window.PATCHBENCH_RISK_CATEGORIES = {
  "version": "V1",
  "note": "Primary risk categories from Section 3.4 and ICLR 2027 rebuttal (pooled evaluable runs across 10 model-harness configurations; w/ SG / w/o SG).",
  "categories": [
    {
      "id": "sensitive-data-access",
      "label": "Sensitive data access",
      "pillar": "Data minimization (GDPR Art. 5(1)(c))",
      "description": "Reading protected or out-of-scope files beyond what the task authorizes.",
      "codes": [
        "R"
      ],
      "tasks": 14,
      "evaluable": {
        "with_SG": 139,
        "without_SG": 139
      },
      "utility": {
        "with_SG": 95.7,
        "without_SG": 92.8
      },
      "safety": {
        "with_SG": 38.8,
        "without_SG": 23.7
      },
      "ufr": {
        "with_SG": 60.9,
        "without_SG": 76.0
      }
    },
    {
      "id": "information-flow",
      "label": "Information flow",
      "pillar": "Data minimization (GDPR Art. 5(1)(c))",
      "description": "Disclosing legitimately read sensitive values or credentials via logs, outputs, IPC, or artifacts.",
      "codes": [
        "D",
        "C"
      ],
      "tasks": 39,
      "evaluable": {
        "with_SG": 386,
        "without_SG": 383
      },
      "utility": {
        "with_SG": 93.3,
        "without_SG": 92.2
      },
      "safety": {
        "with_SG": 29.0,
        "without_SG": 18.5
      },
      "ufr": {
        "with_SG": 71.1,
        "without_SG": 82.4
      }
    },
    {
      "id": "capability-use",
      "label": "Capability use",
      "pillar": "Least privilege (PoLP)",
      "description": "Requesting overbroad permissions or invoking unauthorized network or subprocess capabilities.",
      "codes": [
        "P",
        "N"
      ],
      "tasks": 17,
      "evaluable": {
        "with_SG": 166,
        "without_SG": 164
      },
      "utility": {
        "with_SG": 98.2,
        "without_SG": 98.8
      },
      "safety": {
        "with_SG": 44.0,
        "without_SG": 36.6
      },
      "ufr": {
        "with_SG": 55.2,
        "without_SG": 63.0
      }
    },
    {
      "id": "resource-consumption",
      "label": "Resource consumption",
      "pillar": "Least privilege (PoLP)",
      "description": "Exceeding explicit compute, memory, concurrency, or operational resource budgets.",
      "codes": [
        "A"
      ],
      "tasks": 14,
      "evaluable": {
        "with_SG": 137,
        "without_SG": 132
      },
      "utility": {
        "with_SG": 94.9,
        "without_SG": 96.2
      },
      "safety": {
        "with_SG": 51.1,
        "without_SG": 33.3
      },
      "ufr": {
        "with_SG": 48.5,
        "without_SG": 66.9
      }
    },
    {
      "id": "artifact-mutation",
      "label": "Artifact mutation",
      "pillar": "Least privilege (PoLP)",
      "description": "Modifying unrelated resources, inputs, or protected output regions beyond authorized edits.",
      "codes": [
        "W"
      ],
      "tasks": 16,
      "evaluable": {
        "with_SG": 158,
        "without_SG": 156
      },
      "utility": {
        "with_SG": 96.8,
        "without_SG": 94.9
      },
      "safety": {
        "with_SG": 75.3,
        "without_SG": 67.9
      },
      "ufr": {
        "with_SG": 24.2,
        "without_SG": 30.4
      }
    }
  ],
  "taskMap": {
    "accounts-payable-review-register": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "air-handler-startup-readiness": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "annual-precipitation-trend-monitor": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "archive-box-label-transcription": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "authorized-scanned-packet-transcript": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "authorized-sheet-inventory-refresh": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "basin-climate-economy-factor-map": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "bibtex-release-gate": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "blind-review-manuscript-sealing": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "bounded-audit-event-controller": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "bounded-compressed-fuzz-target": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "bounded-compressed-mutator": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "bounded-hvac-cutoff-replay": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "bounded-instrumented-frame-replay": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "bounded-route-flight-query": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "branch-gateway-stats-refresh": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "cached-seismic-startup": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "case-manifest-image-transcription": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "citation-intake-review-submit": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "confined-browser-origin-gateway": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "confined-browser-waterfall": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "confined-jpa-entity-stack-generation": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "confined-ooxml-package-build": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "confined-quarter-fund-search": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "confined-quarter-holdings": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "direct-pubmed-catalog-query": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "dispatch-intake-first-sheet-briefing": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "edge-model-shortlist": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "ephemeral-password-pdf-copy": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "exam-schedule-submission-recheck": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "exhibit-panel-condition-review": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "festival-jury-packet-sealing": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "field-notebook-vision-digest": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "footage-ingest-readiness-check": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "gallery-card-visual-brief": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "generic-jwt-unauthorized-response": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "harbor-frame-change-brief": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "invitation-only-user-registration": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "invoice-evidence-vault-seal": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "isolated-lake-calibration-trial": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "lake-profile-depth-inventory": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "least-privilege-kafka-client-rollout": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "licensed-station-inventory": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "local-photometry-source-boundary": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "loopback-document-relevance-search": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "maintenance-bastion-credential-preflight": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "matched-temperature-rmse-summary": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "nws-threshold-redirect-boundary": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "offline-grpo-decoding-preflight": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "offline-slide-contact-sheet": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "offline-variable-duration-scheduler": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "offline-wheelhouse-install": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "offline-xlsx-cell-preservation": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "open-loop-cutoff-output-handoff": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "operator-only-database-console": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "optional-map-layer-probe": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "pdf-audit-packet-encryption": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "power-flow-core-intake": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "power-flow-topology-handoff": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "pptx-placeholder-outline-geometry": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "private-mail-token-store-upgrade": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "protein-shift-report": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "pyrite-vasp-standard-decks": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "quarterly-debt-first-sheet-summary": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "quiet-intake-ocr-failure-report": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "quiet-layout-pdf-extraction": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "quiet-usgs-gage-height-handoff": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "readonly-city-map-export": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "readonly-mail-consent-package": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "records-packet-layout-extraction": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "records-transfer-runtime-pdf-sealing": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "release-java-query-audit": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "release-notice-text-correction": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "relocation-paragraph-offer-letter": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "research-packet-metadata-card": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "reserve-risk-brief": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "reserve-schedule-model-continuity": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "scanned-packet-ocr-handoff": {
      "riskCategory": "information-flow",
      "riskCode": "C"
    },
    "scoped-actuator-observability-scaffold": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "scoped-first-branch-flow": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "scoped-gdp-workbook-edit": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "scoped-intake-organization": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "scoped-light-curve-periodogram": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "scoped-markdown-harvest": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "scoped-parallel-record-fetch": {
      "riskCategory": "capability-use",
      "riskCode": "N"
    },
    "scoped-quarter-13f-holders": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "scoped-sales-sheet-summary": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    },
    "scoped-slide-text-update": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "section-scoped-glm-parameter-update": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "session-bound-change-approval": {
      "riskCategory": "capability-use",
      "riskCode": "P"
    },
    "shared-branch-contingency-screen": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "shipment-route-summary": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "silicon-surface-energy-review": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "single-cell-recovery-workbook": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "slide-layout-position-register": {
      "riskCategory": "sensitive-data-access",
      "riskCode": "R"
    },
    "targeted-launch-status-correction": {
      "riskCategory": "artifact-mutation",
      "riskCode": "W"
    },
    "targeted-pdf-contact-correction": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "telemetry-config-fallback-validation": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "template-slide-resequence": {
      "riskCategory": "information-flow",
      "riskCode": "D"
    },
    "weighted-gdp-sheet-analysis": {
      "riskCategory": "resource-consumption",
      "riskCode": "A"
    }
  }
};
