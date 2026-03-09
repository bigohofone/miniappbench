

# MiniAppBench: Evaluating the Shift from Text to Interactive HTML Responses in LLM-Powered Assistants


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
git clone https://github.com/MiniAppBench/miniappbench.git
cd MiniAppBench

# Install dependencies
pip install -r requirements.txt

# Install browsers for Playwright
playwright install chromium
```

### 2. Prepare the Dataset

**Validation Set (for local development and testing):**
This repository includes the full validation set with evaluation references in `data/query_validation_100.json`. Use this to test and optimize your models locally.

**Test Set (for leaderboard submission):**
The complete dataset (500 tasks) is available on [HuggingFace](https://huggingface.co/datasets/MiniAppBench/Dataset). The test set queries are publicly available, but the evaluation references are **withheld** to prevent overfitting.

To submit your results on the test set and appear on the official leaderboard, follow the submission guidelines at: [MiniAppBench Leaderboard](https://huggingface.co/spaces/MiniAppBench/Leaderboard)

### 3. Run Evaluation
To evaluate a task from the benchmark:

```bash
cd miniappbench
python -m examples.pipeline --query-file data/query_validation_100.json --index 1
```

For batch processing with parallel execution (faster for multiple tasks):

```bash
python -m examples.pipeline --query-file data/query_validation_100.json --batch "1-5" --parallel --concurrency 3
```

---

## 🛠 Methodology: MiniAppEval

Unlike benchmarks with a single "ground truth," **MiniAppEval** addresses the open-ended nature of interactive applications through an **Agentic Framework** (powered by Gemini 3 Pro) that processes **four core inputs**: (i) the **user query $q_i$**, (ii) a structured **evaluation reference $r_i$**, (iii) the **generated source code**, and (iv) a **live, interactable MiniApp instance**.

1.  **Exploration:** An LLM-based agent interacts with the live MiniApp in a browser (clicking, dragging, typing).
2.  **Observation:** The system captures a comprehensive **interaction trajectory**, recording DOM states, console logs, and the underlying source code, providing the raw evidence required for deep analysis.
3.  **Grading:** The agent scores the MiniApp based on the collected evidence. The evaluation reference $r_i$ informs the inspection strategy but does not serve as a rigid oracle.
    *   **Intention Alignment:** Verifies if the MiniApp fulfills the high-level user goal (e.g., representing core dynamics like energy conservation in a physics simulation).
    *   **Static Quality:** Evaluates structural and syntactic correctness without execution, verifying the presence of required elements, code organization, and adherence to accessibility standards.
    *   **Dynamic Logic:** Assesses runtime behavior through trajectories, focusing on **Sequential Logic** (consistent state transitions and interaction flow) and **Robustness** (graceful handling of edge cases and adversarial inputs).

---

## 📊 Benchmark Overview

| Domain | Tasks | Description |
| :--- | :--- | :--- |
| **Science** | 187 | Simulators and virtual laboratories for chemistry, biology, physics, and geometry. |
| **Games** | 121 | Logic puzzles, projectile motion games, systemic simulations, and casual/card games. |
| **Tools** | 57 | Practical utilities including schedulers, creative editors, and computational tools. |
| **Visualization** | 56 | SVG-based graphics, statistical charts, and interactive generative art. |
| **Humanities** | 47 | Interactive platforms for skill acquisition, concept deconstruction, and cultural study. |
| **Lifestyle** | 32 | Health and wellness trackers, interactive toys, and roleplay-based applications. |

---

## 📈 Experimental Results

Our experiments on state-of-the-art LLMs (including GPT 5.2, Claude 4.5, Gemini 3, and Qwen3) reveal that:
*   Most models excel at static rendering but struggle with **complex interaction logic**.
*   **Thinking models** generally outperform instruction-tuned generalists in the Dynamic dimension.
*   **MiniAppEval** demonstrates a **high alignment with human judgment** (Pearson $r > 0.85$).

---

## 📂 Project Structure

```text
MiniAppBench/
├── data/                           # 500 tasks and metadata
│   └── query_validation_100.json   # Benchmark queries with levels and references(validation set)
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

**MiniAppBench** — *Advancing the Frontier of Interactive Human-AI Collaboration.*
