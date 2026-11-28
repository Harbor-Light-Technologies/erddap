# Lambda container image for the ERDDAP-compatible tabledap API.
FROM public.ecr.aws/lambda/python:3.13

COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY src/tabledap_aws ${LAMBDA_TASK_ROOT}/tabledap_aws

# Lambda's filesystem is read-only except /tmp.
ENV MPLCONFIGDIR=/tmp/matplotlib \
    DUCKDB_TEMP_DIR=/tmp/duckdb \
    HOME=/tmp

CMD ["tabledap_aws.lambda_handler.handler"]
