FROM jbarlow83/ocrmypdf:v17.15.0

RUN apt install tesseract-ocr-spa

ENTRYPOINT [ "python3" ]

CMD [ "webservice.py" ]
