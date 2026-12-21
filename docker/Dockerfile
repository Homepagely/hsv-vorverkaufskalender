FROM python:3.12-slim
WORKDIR /app
COPY server.py club_profile.py multi_club.py /app/
COPY clubs/ /app/clubs/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/server.py"]
