import json
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select

from database import AppRecord, create_db_and_tables, get_session


# จัดการ Lifecycle ของแอป (สร้างตารางฐานข้อมูลตอนเริ่มต้นเซิร์ฟเวอร์)
@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(title="Universal Student Backend API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"status": "Universal Backend พร้อมใช้งานสำหรับทุกโปรเจกต์!"}


# 1. ดึงข้อมูลทั้งหมด (ส่ง Map/Dictionary อะไรเข้ามาก็คืนกลับไปหน้าตาเดิมเป๊ะ)
@app.get("/api/{collection}")
def get_records(collection: str, session: Session = Depends(get_session)):
    records = session.exec(
        select(AppRecord)
        .where(AppRecord.collection == collection)
        .order_by(AppRecord.id.desc())
    ).all()
    result = []
    for r in records:
        item = json.loads(r.data_json)
        item["id"] = r.id  # แนบ id จากฐานข้อมูลกลับไปด้วยเผื่อใช้ลบ/แก้ไข
        result.append(item)
    return {"items": result}


# 2. บันทึกข้อมูลใหม่ (รับ JSON ได้ทุกโครงสร้าง ไม่จำกัดจำนวนฟิลด์)
@app.post("/api/{collection}")
def create_record(
    collection: str, payload: Dict[str, Any], session: Session = Depends(get_session)
):
    new_record = AppRecord(
        collection=collection,
        data_json=json.dumps(payload, ensure_ascii=False),
    )
    session.add(new_record)
    session.commit()
    session.refresh(new_record)
    saved_item = json.loads(new_record.data_json)
    saved_item["id"] = new_record.id
    return {"message": "บันทึกสำเร็จ!", "item": saved_item}


# 3. แก้ไขข้อมูลตาม id (เผื่อใช้ในอนาคต)
@app.put("/api/{collection}/{record_id}")
def update_record(
    collection: str,
    record_id: int,
    payload: Dict[str, Any],
    session: Session = Depends(get_session),
):
    record = session.get(AppRecord, record_id)
    if not record or record.collection != collection:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูล")

    payload.pop("id", None)  # ป้องกันการบันทึก id ซ้ำเข้าไปใน JSON
    record.data_json = json.dumps(payload, ensure_ascii=False)
    session.add(record)
    session.commit()
    session.refresh(record)

    updated_item = json.loads(record.data_json)
    updated_item["id"] = record.id
    return {"message": "อัปเดตข้อมูลสำเร็จ!", "item": updated_item}


# 4. ลบข้อมูลตาม id
@app.delete("/api/{collection}/{record_id}")
def delete_record(
    collection: str, record_id: int, session: Session = Depends(get_session)
):
    record = session.get(AppRecord, record_id)
    if not record or record.collection != collection:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูล")

    session.delete(record)
    session.commit()
    return {"message": "ลบข้อมูลสำเร็จ!"}