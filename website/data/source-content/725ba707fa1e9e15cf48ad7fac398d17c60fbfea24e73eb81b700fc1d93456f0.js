window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["725ba707fa1e9e15cf48ad7fac398d17c60fbfea24e73eb81b700fc1d93456f0"] = {"text": "from pathlib import Path\nimport sys\n\nsys.path.insert(0, str(Path(__file__).resolve().parent))\nfrom verifier_entry import main\n\nif __name__ == \"__main__\":\n    raise SystemExit(main())\n"};
