from pypdf import PdfReader
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_community.vectorstores import FAISS

def extract_text_from_pdf(pdf_path):
    reader = PdfReader(pdf_path)
    raw_text = ""
    for page in reader.pages:
        text = page.extract_text()
        if text:
            raw_text += text + "\n"
    clean_text = re.sub(r'\n\s*\n', '\n\n', raw_text)
    clean_text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9\s，。！？：；,.!?:;()（）\-\n]', '', clean_text)
    return clean_text

print("⏳ 1. 正在解析 PDF...")
full_text = extract_text_from_pdf("test.pdf")
print(f"✅ 解析完成，共 {len(full_text)} 字。")

print("✂️ 2. 正在进行智能切分...")
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=300,
    chunk_overlap=50,
    separators=["\n\n", "\n", "。", "！", "？", " ", ""]
)
chunks = text_splitter.split_text(full_text)
print(f"✅ 切分完成，共切分为 {len(chunks)} 个文本块。")

print("🧠 3. 正在进行向量化构建 FAISS 库（首次跑需下载模型，请稍等）...")
embeddings = FastEmbedEmbeddings()
vectorstore = FAISS.from_texts(chunks, embeddings)

question = "入职需要提交什么材料？"
print(f"🔍 4. 正在检索问题：{question}")

docs = vectorstore.similarity_search(question, k=1)

print("\n🎯 检索到的最相关段落：")
print("-" * 40)
print(docs[0].page_content)
print("-" * 40)