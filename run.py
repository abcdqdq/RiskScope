"""Rebuild the research deliverables from this directory."""
from pathlib import Path
import subprocess
import sys
import argparse


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--download',action='store_true',help='replace the frozen inputs with online versions')
    cli.add_argument('--pdf',action='store_true',help='export PDFs with Playwright and Chromium')
    args=cli.parse_args()
    root=Path(__file__).resolve().parent
    def execute(*parts):
        subprocess.run([sys.executable,*parts],cwd=root,check=True)
    execute('etl.py',*(['--download'] if args.download else []))
    execute('research.py')
    execute('inference.py')
    execute('universe.py')
    execute('-m','unittest','discover','-s','tests','-v')
    execute('reports.py',*(['--pdf'] if args.pdf else []))
    execute('reports_en.py',*(['--pdf'] if args.pdf else []))
    execute('dashboard.py')
    execute('preview.py')
    print('Dashboard ready:',root/'output/RiskScope.html')


if __name__=='__main__':
    main()
