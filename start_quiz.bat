@echo off
echo Starting SC-200 Flashcard Quiz...
start "" http://localhost:8787/index.html
python -m http.server 8787 --directory "%~dp0"
