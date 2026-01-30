# MiniAppBench: valuating the Shift from Text to Interactive HTML Responses in LLM-Powered Assistants


> **Human-AI interaction is evolving from static text responses to dynamic, interactive applications.** 

**MiniAppBench** is the first comprehensive benchmark designed to evaluate **principle-driven, interactive application generation**. While traditional benchmarks focus on static layouts or algorithmic snippets, MiniAppBench shifts the paradigm toward **MiniApps**—HTML-based applications that require both visual rendering and complex interaction logic.

---

## 🌟 Key Features

*   **Real-World Scale:** Distilled from a production-level application with over **10 million** real-world generations.
*   **Diverse Domains:** 500 rigorous tasks spanning 6 domains: **Science, Games, Tools, Visualization, Humanities, and Lifestyle**.
*   **MiniAppEval Framework:** An agentic evaluation system that uses browser automation to perform human-like exploratory testing.
*   **Multi-Dimensional Scoring:** Systematically assesses applications across **Intention, Static, and Dynamic** dimensions.

---

## 🚀 Quick Start

### 1. Installation
MiniAppEval leverages [Playwright](https://playwright.dev/) for browser automation.

```bash
# Clone the repository
git clone https://anonymous.4open.science/r/MiniAppBench
cd MiniAppBench

# Install dependencies
pip install -r requirements.txt

# Install browsers for Playwright
playwright install chromium
```

### 2. Prepare the Dataset
The benchmark tasks are located in `data/tasks.json`. Each task includes a user query and specific principles for interaction.

### 3. Run Evaluation
To evaluate a generated `index.html` file:

```bash
python evaluate.py --model_output path/to/index.html --task_id 001
```

---

## 🛠 Methodology: MiniAppEval

Unlike benchmarks with a single "ground truth," **MiniAppEval** addresses the open-ended nature of interactive applications through an **Agentic Framework**:

1.  **Exploration:** An LLM-based agent interacts with the generated MiniApp in a headless browser (clicking, dragging, typing).
2.  **Observation:** The system captures screenshots, DOM states, and console logs.
3.  **Grading:**
    *   **Intention Alignment:** Does it follow the user query?
    *   **Static Quality:** Is the UI layout professional and free of visual bugs?
    *   **Dynamic Logic:** Does the interaction logic (e.g., game physics, tool calculation) adhere to real-world principles?

---

## 📊 Benchmark Overview

| Domain | Tasks | Description |
| :--- | :--- | :--- |
| **Science** | 187 | Interactive simulators for physics, chemistry, biology, and math calculators. |
| **Games** | 121 | Physics-based puzzles, strategy board games, and arcade-style interactions. |
| **Tools** | 57 | Productivity dashboards, unit converters, and functional management utilities. |
| **Visualization** | 56 | Dynamic data charts, interactive maps, and creative generative art patterns. |
| **Humanities** | 47 | Linguistic analysis tools, historical timelines, and psychological assessments. |
| **Lifestyle** | 32 | Health trackers, recipe assistants, and personalized schedule planners. |

---

## 📈 Experimental Results

Our experiments on state-of-the-art LLMs (including GPT-4o, Claude 3.5, Gemini 1.5, and Qwen3) reveal that:
*   Most models excel at static rendering but struggle with **complex interaction logic**.
*   **Thinking models** generally outperform instruction-tuned generalists in the Dynamic dimension.
*   **MiniAppEval** demonstrates a **high alignment with human judgment** (Pearson $r > 0.85$).

---

## 📂 Project Structure

```text
MiniAppBench/
├── data/                           # 500 tasks and metadata
│   └── query.json                 # Benchmark queries with levels and references
├── miniappbench/                   # MiniAppEval core logic
│   ├── aworld/                     # Agent framework and evaluation engine
│   └── examples/                   # Pipeline scripts and utilities
│       ├── pipeline.py             # Main pipeline: Generate -> Compile -> Evaluate
│       ├── run_pipeline.sh         # Quick start script
│       ├── scripts/                 # Core pipeline scripts
│       │   ├── generate_project.py # Code generation
│       │   ├── build_from_ai_output.py  # React project compilation
│       │   ├── extract_html_js.py  # HTML compilation
│       │   └── agent_eval.py       # Evaluation execution
│       └── README.md               # Pipeline usage guide
├── generated_miniapps/             # Generated artifacts and results
│   ├── output/                     # Compiled projects (React/HTML)
│   ├── raw_web/                    # Raw LLM outputs
│   └── logs/                       # Token usage logs
├── requirements.txt                # Python dependencies
└── README.md                       # This file
```

---

## 🔒 Anonymous Statement
This repository is part of an anonymous submission to **ICML 2026**. To maintain the double-blind review process, all identifying information has been removed.

---
**MiniAppBench** — *Advancing the Frontier of Interactive Human-AI Collaboration.*
