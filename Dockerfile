# Two images from one file:
#   docker build --target test .      the app with the coverage recorder around it, for the test stages
#   docker build --target release .   the plain app, what we would deliver
# Neither has test data inside. Mount the folder at /data and set BILLPAY_PASSWORD.
FROM python:3.13.18-slim AS base
WORKDIR /app
COPY app/ /app/
ENV BILLPAY_HOST=0.0.0.0 BILLPAY_DB=/tmp/billpay.db BILLPAY_DATA=/data PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8085

FROM base AS test
RUN pip install --no-cache-dir coverage==7.18.0
COPY .coveragerc /etc/coveragerc
CMD ["coverage", "run", "--rcfile=/etc/coveragerc", "server.py"]

FROM base AS release
RUN useradd --system --no-create-home billpay
USER billpay
CMD ["python", "server.py"]
