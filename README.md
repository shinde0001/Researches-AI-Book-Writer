# PaperSleuth

**A multi-agent research assistant that reads the papers, then shows you what they miss.**

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Gemini](https://img.shields.io/badge/LLM-Gemini-orange)
![Sources](https://img.shields.io/badge/sources-OpenAlex%20%7C%20arXiv-green)

Give PaperSleuth any research topic. It finds relevant papers, reads them in full where a free PDF exists, compares them, and writes a cited report. The report covers what is settled, what is disputed, what is still open, and which ideas only appear when papers are read side by side.

It is useful whether you are new to a topic or already know it well and want to find the next question.

## What you get

| Section | What it tells you |
|---|---|
| **Short answer, simple and deeper explanations** | The topic at three levels of detail |
| **Where the focus is, and why** | The main themes, how many of the papers work on each, and what draws attention there |
| **Settled and disputed** | What several papers agree on, and where results conflict |
| **Still pending** | Open questions, why they are open, and a concrete next step for each |
| **Good and weak** | Strengths and weaknesses across the papers |
| **Hidden clues** | Testable ideas that link two or more papers, with a check for existing work |
| **Reading order** | Where to start, plus links to every paper used |

### Example

From a real run on *"Why do large language models hallucinate, and does retrieval augmented generation fix it?"*, which found 137 papers and read 25, 24 of them in full:

> **Where papers disagree:** Some studies find that adding random or irrelevant documents reduces attention focus and harms generation, while others report that adding irrelevant documents avoids entropy collapse and improves performance. [3][18]

## Quick start

You need Python 3.10 or later and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/shinde0001/multi-agent-system-.git
cd multi-agent-system-
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a file named `.env` in the project folder:

```ini
GEMINI_API_KEY="your_api_key_here"
```

Then run it:

```bash
python3 main.py
```

PaperSleuth asks for your topic, what you already know or want to find out, and how many papers to read. It writes for an expert reader unless you choose another `--level`.

## Usage

You can also give everything in one command:

```bash
python3 main.py "gut microbiome and depression" \
  --known "I know the animal studies. What is missing in humans?" \
  --papers 40
```

| Option | Meaning | Default |
|---|---|---|
| `topic` | The topic or question to research | asked when you run it |
| `--level` | How well you know the topic: `new`, `some` or `expert` | `expert` |
| `--known` | What you already know, or want to find out | empty |
| `--papers` | How many papers to read, from 5 to 100 | `25` |

Each run gets its own folder in `output/`:

| File | Contents |
|---|---|
| `report.pdf` | The report, ready to read or share |
| `report.md` | The same report in Markdown |
| `paper_notes.json` | Structured notes on each paper, with the supporting quotes |

## How it works

```mermaid
graph TD
    U([Your topic and what you know]) --> F[Finder]
    F -->|relevant papers| R[Reader]
    R -->|notes with verified quotes| A[Analyst]
    A -->|themes, gaps, hidden clues| C[Fact-checker]
    C -->|supported points| N[Novelty check]
    N --> W[Writer]
    W -->|draft| C2[Fact-checker]
    C2 -->|problems to fix, once| W
    C2 --> O([Report and notes])
```

| Agent | Job |
|---|---|
| **Finder** | Plans the searches, queries OpenAlex and arXiv, and picks the most relevant papers, keeping room for recent work |
| **Reader** | Reads each paper and records its findings, limitations and stated future work |
| **Analyst** | Compares all the papers, then searches again to see whether each hidden clue has already been studied |
| **Fact-checker** | Checks claims against the papers they cite |
| **Writer** | Explains the results at the right level for the reader |

## How it stays grounded

These rules are enforced in code, not left to the model:

- **Real quotes only.** A finding is dropped if its supporting quote is not in the paper.
- **No invented sources.** Only papers that were read can be cited. Links come from the databases, not the model.
- **More than one paper.** A "settled" point or a hidden clue needs at least two papers.
- **Unsupported claims are removed.** The report says how many were.
- **No evidence, no report.** With fewer than 5 relevant papers, it stops instead of writing from memory.

## Configuration

These optional settings go in `.env`:

| Setting | Purpose | Default |
|---|---|---|
| `GEMINI_MODEL` | The Gemini model to use | `gemini-3.5-flash-lite` |
| `GEMINI_MIN_DELAY_SECONDS` | The shortest gap between Gemini calls. Raise it if you see 429 errors | `4` |
| `OPENALEX_API_KEY` | Your own OpenAlex key, for a larger search allowance | none |

## Limitations

- **It reads a sample, not the whole field.** "Pending" and "not found" mean not seen in the papers or searches of that run.
- **Some papers are read from the abstract only**, usually because they are behind a paywall. The report marks them.
- **Hidden clues are ideas to test, not findings.**
- **The fact-checking is done by AI.** Open the original paper before you rely on a claim.
- **Paper quality is not scored.** A little-known preprint can count as much as a major journal article.
- **Free services have limits.** Gemini and OpenAlex both restrict how much you can use without paying.

## Project structure

```text
main.py            Command line
orchestrator.py    Runs the steps in order
agents/            The five agents
prompts/           Instructions for each agent task
tools/             Paper search and PDF reading
models/            Data structures passed between agents
citations.py       Quote and citation rules
report.py          Markdown and PDF output
tests/             Automated tests
```

Run the tests with:

```bash
python3 -m unittest discover -s tests
```

## Built with

[Google Gen AI SDK](https://github.com/googleapis/python-genai), [OpenAlex](https://openalex.org), [arXiv](https://arxiv.org), [pypdf](https://github.com/py-pdf/pypdf), [Pydantic](https://docs.pydantic.dev), [md2pdf](https://github.com/jmaupetit/md2pdf) and [Rich](https://github.com/Textualize/rich).

Thank you to arXiv for use of its open access interoperability.
