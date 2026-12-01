# W13 无界面数据任务镜像；桌面/浏览器另在课程沙箱运行。
FROM python:3.12.8-slim-bookworm
WORKDIR /app
COPY project.py runtime_contract.py /app/
USER 65534:65534
ENTRYPOINT ["python", "/app/project.py"]
