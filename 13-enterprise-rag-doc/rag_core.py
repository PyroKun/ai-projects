import os
from pypdf import PdfReader
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_community.vectorstores import FAISS
import requests
from dotenv import load_dotenv

load_dotenv()
# 这里用你根目录的 key，如果跑不通，直接写死 API_KEY = "sk-xxx"
API_KEY = os.getenv("DEEPSEEK_API_KEY") 

def extract_and_clean_pdf(pdf_path):
    reader = PdfReader(pdf_path)
    raw_text = ""
    for page in reader.pages:
        text = page.extract_text()
        if text:
            raw_text += text + "\n"
    clean_text = re.sub(r'\n\s*\n', '\n\n', raw_text)
    return clean_text

def process_pdf_and_ask(pdf_path, question):
    print(f"⏳ 1. 正在解析 PDF: {pdf_path}")
    text = extract_and_clean_pdf(pdf_path)
    
    print("✂️ 2. 正在进行企业级语义切分...")
    # 核心：chunk_size=500 表示每块大约500字，overlap=50 表示相邻块重叠50字防止断句
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", "。", "！", "？", " ", ""]
    )
    chunks = text_splitter.split_text(text)
    print(f"   -> 成功切分为 {len(chunks)} 个文本块。")
    
    print("🧠 3. 正在进行向量化并构建 FAISS 向量库...")
    embeddings = FastEmbedEmbeddings()
    # 这里每次都会在内存里临时建库，真实企业会像上个项目一样存到硬盘
    vectorstore = FAISS.from_texts(chunks, embeddings)
    
    print(f"🔍 4. 用户提问: {question}")
    docs = vectorstore.similarity_search(question, k=2) # 找出最相关的 2 块
    context = "\n---\n".join([d.page_content for d in docs])
    
    print("🤖 5. 正在呼叫大模型生成答案...")
    prompt = f"请严格根据以下参考资料回答问题。如果找不到答案，直接回答“资料未提及”。\n\n【参考资料】：\n{context}\n\n【问题】：{question}"
    
    url = "https://api.deepseek.com/chat/completions"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    data = {"model": "deepseek-chat", "messages": [{"role": "user", "content": prompt}]}
    
    res = requests.post(url, headers=headers, json=data).json()
    print("\n✅ 最终回答：\n" + res["choices"][0]["message"]["content"])

if __name__ == "__main__":
    # 确保你当前目录下有 test.pdf 文件！
    # 把问题换成你这本 PDF 里的内容，比如："这份文档讲了什么？" 或具体细节
    process_pdf_and_ask("test.pdf", "这份文档的核心内容是什么？")