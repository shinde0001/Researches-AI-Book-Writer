import argparse
import logging
import sys

from rich.console import Console
from rich.prompt import IntPrompt, Prompt

from config import DEFAULT_PAPERS, MIN_PAPERS
from models.analysis import ResearchRequest

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
console = Console()


def parse_request() -> ResearchRequest:
    parser = argparse.ArgumentParser(prog="main.py", description="PaperSleuth reads many research papers on a topic and explains what they show together.")
    parser.add_argument("topic", nargs="?", help="the topic or question to research")
    parser.add_argument("--level", choices=["new", "some", "expert"], default="expert", help="how well you know the topic (default expert)")
    parser.add_argument("--known", default="", help="what you already know, or what you want to find out")
    parser.add_argument("--papers", type=int, default=DEFAULT_PAPERS, help=f"papers to read (default {DEFAULT_PAPERS})")
    args = parser.parse_args()
    if not args.topic:
        args.topic = Prompt.ask("What topic do you want to research?")
        args.known = Prompt.ask("What do you already know, or want to find out? (Enter to skip)", default="", show_default=False)
        args.papers = IntPrompt.ask("How many papers should it read?", default=DEFAULT_PAPERS)
    if not args.topic.strip():
        parser.error("the topic is empty")
    if not MIN_PAPERS <= args.papers <= 100:
        parser.error(f"the number of papers must be between {MIN_PAPERS} and 100")
    return ResearchRequest(topic=args.topic.strip(), level=args.level, known=args.known.strip(), max_papers=args.papers)


def main() -> int:
    try:
        request = parse_request()
        from orchestrator import Orchestrator  # slow import, so --help stays fast
        return 0 if Orchestrator(request).run() else 1
    except KeyboardInterrupt:
        console.print("\nCancelled.")
    except Exception as e:
        console.print(f"\nError: {e}", style="red", markup=False)
    return 1


if __name__ == "__main__":
    sys.exit(main())
