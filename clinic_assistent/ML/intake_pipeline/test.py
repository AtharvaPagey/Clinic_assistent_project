from ML.intake_pipeline.inputDetector import InputProcessor
from ML.intake_pipeline.reportExtractor import ReportExtractor

detector = InputProcessor()
extractor = ReportExtractor(modelName="llama3.2:3b")

filePath = "/home/shash/projects/ai_cdss/data/report.pdf"

text = detector.extract_text(filepath=filePath)
print(text)
res = extractor.extractReportData(text)
print(res)
