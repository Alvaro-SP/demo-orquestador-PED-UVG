FROM python:3.11-slim
WORKDIR /app
COPY server.py ./
COPY templates ./templates
RUN pip install flask
EXPOSE 5000
CMD ["python", "server.py"]
# comando para crear la imagen: docker build -t appuvg .
# comando para correr el contenedor: docker run -d --name appuvg -p 5000:5000 appuvg