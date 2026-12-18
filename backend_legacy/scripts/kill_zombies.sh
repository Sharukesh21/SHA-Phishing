#!/bin/bash
# kill_zombies.sh - Runs via cron every 2 hours
# Sweeps orphaned Playwright and headless Chromium processes to prevent OOM
echo "Sweeping orphaned browser processes..."
pkill -f "chromium-browser"
pkill -f "playwright"
echo "Sweep complete."
