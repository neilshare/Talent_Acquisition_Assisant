#!/bin/bash
# Kill processes occupying dev ports (8000 backend, 3000 frontend)

for port in 8000 3000; do
    pid=$(lsof -ti :"$port")
    if [ -n "$pid" ]; then
        echo "Killing PID $pid on port $port"
        kill -9 $pid
    else
        echo "Port $port is free"
    fi
done
