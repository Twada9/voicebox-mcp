docker stop voicevox
docker rm voicevox

docker run -d --name voicevox \
  -p 50021:50021 \
  voicevox/voicevox_engine:latest
