FROM python:3.14-slim
WORKDIR /app
COPY receptor.py .
USER 65534:65534
EXPOSE 8081
CMD ["python", "-u", "receptor.py"]
