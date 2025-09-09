from flask import Flask, jsonify, request
import mysql.connector
from flask_cors import CORS
from datetime import datetime
import os
from werkzeug.utils import secure_filename
from flask import Flask, request, jsonify, send_from_directory
import json
import traceback

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "http://localhost:3000"}})

BASE_DIR = os.getcwd()
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads', 'section5')
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def create_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="1234",
        database="mqa_database",
        charset="utf8mb4"
    )

def get_course_id(course_code, teacher_id):
    conn = create_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT course_id FROM course WHERE course_code = %s AND teacher_id = %s", (course_code, teacher_id))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result[0] if result else None


def convert_datetime_to_thai(datetime_obj):
    months_thai = [
        "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
        "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"
    ]
    date = datetime_obj
    thai_month = months_thai[date.month - 1]
    thai_year = date.year + 543
    return f"{date.day} {thai_month} {thai_year} {date.hour:02d}:{date.minute:02d}"

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(%s)", (email,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if user:
        return jsonify({'success': True, 'message': 'เข้าสู่ระบบสำเร็จ', 'user': user})
    else:
        return jsonify({'success': False, 'message': 'ไม่พบบัญชีผู้ใช้นี้'}), 401

@app.route('/api/mqa3-data', methods=['GET'])
@app.route('/api/mqa4-data', methods=['GET'])
@app.route('/api/mqa5-data', methods=['GET'])
@app.route('/api/mqa6-data', methods=['GET'])
def get_mqa_data():
    teacher_id = request.args.get('teacher_id')
    if not teacher_id:
        return jsonify({"message": "Missing teacher_id"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT course_code, course_name
        FROM course
        WHERE teacher_id = %s
    """, (int(teacher_id),))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(results)

# ✅ ดึงข้อมูล Learning Outcomes ตาม course_code
@app.route('/api/learning-outcomes', methods=['GET'])
def get_learning_outcomes():
    course_code = request.args.get('course_code', '04-03-101')
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, section_name, item_text FROM learning_outcomes WHERE course_code = %s",
            (course_code,)
        )
        results = cursor.fetchall()
        return jsonify(results)
    except Exception as e:
        print("Error:", e)
        return jsonify({"success": False, "message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/get-subject-learning-outcomes-by-code', methods=['GET'])
def get_subject_learning_outcomes_by_code():
    course_code = request.args.get('course_code')
    if not course_code:
        return jsonify({"message": "Missing course_code"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT slo.emphasis, lo.item_text, lo.section_name, lo.id as learning_outcome_id
            FROM subject_learning_outcomes slo
            JOIN learning_outcomes lo ON slo.learning_outcome_id = lo.id
            JOIN course c ON slo.course_id = c.course_id
            WHERE c.course_code = %s
        """, (course_code,))
        results = cursor.fetchall()
        return jsonify(results)
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


# ✅ เพิ่ม, อัปเดต, ลบ ข้อมูล Learning Outcomes
@app.route('/api/learning-outcomes', methods=['POST'])
def save_learning_outcomes():
    data = request.get_json()
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    course_code = data.get("course_code", "04-03-101")
    section_name = data.get("section_name")
    items = data.get("items", [])

    if not section_name:
        return jsonify({"success": False, "message": "Missing section_name"}), 400

    try:
        # ✅ ดึง id เดิมจากฐานข้อมูลเพื่อตรวจสอบรายการที่ถูกลบ
        cursor.execute(
            "SELECT id FROM learning_outcomes WHERE course_code = %s AND section_name = %s",
            (course_code, section_name)
        )
        existing_ids = {row['id'] for row in cursor.fetchall()}
        sent_ids = set()

        # ✅ ตรวจสอบแต่ละรายการที่ส่งมาจาก frontend
        for item in items:
            item_id = item.get("id")
            text = item.get("text", "").strip()

            if item_id:
                sent_ids.add(item_id)
                if text:
                    # ✅ แก้ไขรายการเดิม
                    cursor.execute(
                        "UPDATE learning_outcomes SET item_text = %s WHERE id = %s",
                        (text, item_id)
                    )
                else:
                    # ✅ ลบรายการที่ข้อความถูกลบออกจาก frontend
                    cursor.execute(
                        "DELETE FROM learning_outcomes WHERE id = %s",
                        (item_id,)
                    )
            elif text:
                # ✅ เพิ่มรายการใหม่ (ที่ยังไม่มี id)
                cursor.execute(
                    "INSERT INTO learning_outcomes (course_code, section_name, item_text) VALUES (%s, %s, %s)",
                    (course_code, section_name, text)
                )

        # ✅ ลบรายการที่ไม่ได้ส่งมาจาก frontend (ถูกลบทั้งข้อ)
        ids_to_delete = existing_ids - sent_ids
        for del_id in ids_to_delete:
            cursor.execute(
                "DELETE FROM learning_outcomes WHERE id = %s",
                (del_id,)
            )

        conn.commit()
        return jsonify({"success": True, "message": "บันทึกข้อมูลเรียบร้อยแล้ว"})

    except Exception as e:
        conn.rollback()
        print("Error:", e)
        return jsonify({"success": False, "message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500

    finally:
        cursor.close()
        conn.close()

@app.route('/api/subjects', methods=['GET'])
def get_subjects():
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT 
                course_id AS id, 
                course_code, 
                course_name, 
                Credit_details AS credits 
            FROM course
        """)
        subjects = cursor.fetchall()
        return jsonify(subjects)
    except Exception as e:
        print("Error:", e)
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/get-subject-learning-outcomes/<int:course_id>', methods=['GET'])
def get_subject_learning_outcomes(course_id):
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT slo.emphasis, lo.item_text, lo.section_name, lo.id as learning_outcome_id
            FROM subject_learning_outcomes slo
            JOIN learning_outcomes lo ON slo.learning_outcome_id = lo.id
            WHERE slo.course_id = %s
        """, (course_id,))
        results = cursor.fetchall()
        return jsonify(results)
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/save-subject-learning-outcomes', methods=['POST'])
def save_subject_learning_outcomes():
    data = request.json.get('data', [])
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        for item in data:
            course_id = item['course_id']
            learning_outcome_id = item['learning_outcome_id']
            emphasis = item['emphasis']

            cursor.execute("""
                SELECT id FROM subject_learning_outcomes
                WHERE course_id = %s AND learning_outcome_id = %s
            """, (course_id, learning_outcome_id))
            existing = cursor.fetchone()

            if existing:
                cursor.execute("""
                    UPDATE subject_learning_outcomes
                    SET emphasis = %s
                    WHERE id = %s
                """, (emphasis, existing['id']))
            else:
                cursor.execute("""
                    INSERT INTO subject_learning_outcomes (course_id, learning_outcome_id, emphasis)
                    VALUES (%s, %s, %s)
                """, (course_id, learning_outcome_id, emphasis))

        conn.commit()
        return jsonify({"success": True, "message": "บันทึกเรียบร้อยแล้ว"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()
        
@app.route('/api/get-saved-emphasis', methods=['GET'])
def get_saved_emphasis():
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT course_id, learning_outcome_id, emphasis
            FROM subject_learning_outcomes
        """)
        return jsonify(cursor.fetchall())
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course/section1', methods=['GET'])
def get_course_section1():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "Missing course_code or teacher_id"}), 400

    print(f"⛳ ตรวจสอบ course_code={course_code}, teacher_id={teacher_id}")

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    # ตรวจสอบว่ามี course หรือไม่
    cursor.execute("SELECT * FROM course WHERE course_code = %s AND teacher_id = %s", (course_code, teacher_id))
    course_check = cursor.fetchone()

    if course_check:
        cursor.execute(
            "UPDATE course SET last_updated = NOW() WHERE course_code = %s AND teacher_id = %s",
            (course_code, teacher_id)
        )
        conn.commit()
    else:
        cursor.close()
        conn.close()
        print("❌ course not found")
        return jsonify({"message": "Course not found"}), 404

    query = """
        SELECT c.course_code, c.course_name, c.credit_details,
               cur.curriculum_detail, cat.category_type,
               CONCAT(u.firstname, ' ', u.surname) AS teacher_name,
               c.semester, c.pre_requisites, c.co_requisites,
               c.location, c.last_updated
        FROM course c
        JOIN curriculum cur ON c.curriculum_id = cur.curriculum_id
        JOIN coursecategory cat ON c.branch_id = cat.course_category_id
        JOIN users u ON c.teacher_id = u.teacher_id
        WHERE c.course_code = %s AND c.teacher_id = %s
    """
    cursor.execute(query, (course_code, teacher_id))
    course = cursor.fetchone()
    cursor.close()
    conn.close()

    if course:
        if course["last_updated"]:
            course["last_updated"] = convert_datetime_to_thai(course["last_updated"])
        return jsonify(course)
    else:
        return jsonify({"message": "Course details not found"}), 404
    
@app.route('/course/section1', methods=['POST'])
def post_course_section1():
    """
    จัดการการบันทึก (แทรกหรืออัปเดต) ข้อมูลส่วนที่ 1 ของรายวิชา
    พร้อมกับอัปเดตข้อมูลในตาราง section1 ถ้าจำเป็น
    """
    data = request.get_json()

    # แยกข้อมูลจาก payload ของ request
    course_code = data.get('courseCode')
    course_name = data.get('courseName')
    credit_details = data.get('credit')
    curriculum_detail = data.get('curriculum')
    category_type = data.get('major')  # 'major' from frontend maps to 'category_type' in DB
    instructor_name = data.get('instructor')  # นี่คือชื่ออาจารย์ที่ถูกรวมกัน (firstname + surname)
    semester = data.get('semester')
    pre_requisites = data.get('prerequisite')
    co_requisites = data.get('corequisite')
    location = data.get('location')
    teacher_id_from_payload = data.get('teacher_id')  # รับ teacher_id จาก payload

    # ตรวจสอบความถูกต้องเบื้องต้นสำหรับฟิลด์ที่จำเป็น
    if not all([course_code, course_name, credit_details, curriculum_detail, category_type, semester, location]):
        return jsonify({"message": "Missing one or more required fields (courseCode, courseName, credit, curriculum, major, semester, location)"}), 400

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. ดึง curriculum_id จาก curriculum_detail
        cursor.execute("SELECT curriculum_id FROM curriculum WHERE curriculum_detail = %s", (curriculum_detail,))
        curriculum_result = cursor.fetchone()
        if not curriculum_result:
            return jsonify({"message": f"ไม่พบหลักสูตร '{curriculum_detail}' ในฐานข้อมูล กรุณาตรวจสอบข้อมูลที่ป้อน"}), 404
        curriculum_id = curriculum_result['curriculum_id']

        # 2. ดึง branch_id (course_category_id) จาก category_type (major)
        cursor.execute("SELECT course_category_id FROM coursecategory WHERE category_type = %s", (category_type,))
        category_result = cursor.fetchone()
        if not category_result:
            return jsonify({"message": f"ไม่พบประเภทรายวิชา '{category_type}' ในฐานข้อมูล กรุณาตรวจสอบข้อมูลที่ป้อน"}), 404
        branch_id = category_result['course_category_id']

        # 3. กำหนด final_teacher_id
        final_teacher_id = None
        if teacher_id_from_payload:
            cursor.execute("SELECT teacher_id FROM users WHERE teacher_id = %s", (teacher_id_from_payload,))
            teacher_result = cursor.fetchone()
            if teacher_result:
                final_teacher_id = teacher_result['teacher_id']

        if not final_teacher_id and instructor_name:
            name_parts = instructor_name.split(' ', 1)
            if len(name_parts) == 2:
                firstname, surname = name_parts
                cursor.execute("SELECT teacher_id FROM users WHERE firstname = %s AND surname = %s", (firstname, surname))
                teacher_result = cursor.fetchone()
                if teacher_result:
                    final_teacher_id = teacher_result['teacher_id']

        if not final_teacher_id:
            return jsonify({"message": "ไม่สามารถระบุอาจารย์ได้ กรุณาตรวจสอบ teacher_id หรือชื่ออาจารย์ว่าถูกต้อง"}), 400

        # ตรวจสอบว่ารายวิชามีอยู่แล้วสำหรับ course_code และ final_teacher_id นี้หรือไม่
        cursor.execute("SELECT * FROM course WHERE course_code = %s AND teacher_id = %s", (course_code, final_teacher_id))
        existing_course = cursor.fetchone()

        if existing_course:
            # อัปเดตข้อมูลรายวิชาที่มีอยู่
            update_query = """
                UPDATE course
                SET course_name = %s, credit_details = %s, curriculum_id = %s,
                    branch_id = %s, semester = %s, pre_requisites = %s,
                    co_requisites = %s, location = %s, last_updated = NOW()
                WHERE course_code = %s AND teacher_id = %s
            """
            cursor.execute(update_query, (
                course_name, credit_details, curriculum_id, branch_id,
                semester, pre_requisites, co_requisites, location,
                course_code, final_teacher_id
            ))
            conn.commit()

            course_id = existing_course['course_id']  # ใช้ course_id ที่มีอยู่แล้ว
        else:
            # แทรกข้อมูลรายวิชาใหม่
            insert_query = """
                INSERT INTO course
                (course_code, course_name, credit_details, curriculum_id, branch_id,
                 teacher_id, semester, pre_requisites, co_requisites, location, last_updated)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            """
            cursor.execute(insert_query, (
                course_code, course_name, credit_details, curriculum_id, branch_id,
                final_teacher_id, semester, pre_requisites, co_requisites, location
            ))
            conn.commit()
            course_id = cursor.lastrowid  # ใช้ ID ของ course ที่เพิ่งเพิ่ม

        # 4. อัปเดตข้อมูลในตาราง `section1` หากมีข้อมูลแล้ว
        # ตรวจสอบว่ามีข้อมูลใน `section1` สำหรับ `course_id` นี้หรือไม่
        cursor.execute("SELECT * FROM section1 WHERE course_id = %s", (course_id,))
        section1_record = cursor.fetchone()

        if section1_record:
            # ถ้ามีข้อมูลอยู่แล้วก็ไม่ต้องเพิ่ม
            update_section_query = "UPDATE section1 SET course_id = %s WHERE course_id = %s"
            cursor.execute(update_section_query, (course_id, course_id))
        else:
            # ถ้าไม่มีข้อมูล ให้เพิ่มข้อมูลใหม่
            insert_section_query = "INSERT INTO section1 (course_id) VALUES (%s)"
            cursor.execute(insert_section_query, (course_id,))

        conn.commit()

        return jsonify({"message": "เพิ่มข้อมูลส่วนที่ 1 ของรายวิชาเรียบร้อยแล้ว", "course_code": course_code}), 201

    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    except Exception as e:
        conn.rollback()
        return jsonify({"message": f"เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- เส้นทาง GET สำหรับ Section 2 ---
@app.route('/course/section2', methods=['GET'])
def get_course_section2():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')
    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    # เพิ่ม buffered=True ในการสร้าง cursor
    cursor = conn.cursor(dictionary=True, buffered=True)
    
    response_data = {
        "course_objectives": [], # นี่จะเป็นรายการของจุดมุ่งหมายแต่ละข้อ
        "course_development_objectives": "" # นี่จะเป็นสตริงเดียว
    }

    try:
        # 1. ดึง course_development_objectives จากตาราง 'section2' (มีรายการเดียวต่อ course_id)
        # สมมติว่าตาราง section2 เก็บ course_development_objectives และมีเพียงหนึ่งรายการต่อ course_id
        cursor.execute("SELECT course_development_objectives FROM section2 WHERE course_id = %s", (course_id,))
        dev_objective_result = cursor.fetchone()
        if dev_objective_result:
            response_data["course_development_objectives"] = dev_objective_result["course_development_objectives"] or ""

        # 2. ดึง course_objectives หลายรายการจากตารางใหม่ 'course_objective_items_section2'
        cursor.execute("SELECT objective_text FROM course_objective_items_section2 WHERE course_id = %s ORDER BY objective_item_id", (course_id,))
        objective_items_results = cursor.fetchall()
        response_data["course_objectives"] = [item["objective_text"] for item in objective_items_results]

        return jsonify(response_data)

    except mysql.connector.Error as err:
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการดึงข้อมูล Section 2 (GET): {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- เส้นทาง POST สำหรับ Section 2 ---
@app.route('/course/section2', methods=['POST'])
def post_course_section2():
    data = request.get_json()

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    # Frontend จะส่ง course_objectives มาเป็นรายการ/อาร์เรย์ของสตริง
    course_objectives_list = data.get('course_objectives', [])
    course_development_objectives = data.get('course_development_objectives')

    # ตรวจสอบความถูกต้องเบื้องต้น
    if not course_code or not teacher_id or course_development_objectives is None: # course_objectives_list สามารถเป็นค่าว่างได้
        return jsonify({"message": "ขาด course_code, teacher_id, หรือ course_development_objectives"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # จัดการ course_development_objectives (รายการเดียวต่อ course_id ในตาราง 'section2')
        # ตรวจสอบว่ามีรายการสำหรับ course_id นี้ในตาราง 'section2' หรือไม่
        cursor.execute("SELECT section2_id FROM section2 WHERE course_id = %s", (course_id,))
        existing_section2_entry = cursor.fetchone()

        if existing_section2_entry:
            # อัปเดต course_development_objectives ที่มีอยู่
            update_query_dev_obj = """
                UPDATE section2
                SET course_development_objectives = %s
                WHERE course_id = %s
            """
            cursor.execute(update_query_dev_obj, (course_development_objectives, course_id))
        else:
            # แทรกรายการใหม่สำหรับ course_development_objectives
            insert_query_dev_obj = """
                INSERT INTO section2 (course_id, course_development_objectives)
                VALUES (%s, %s)
            """
            cursor.execute(insert_query_dev_obj, (course_id, course_development_objectives))
        
        # จัดการ course_objectives (หลายรายการในตาราง 'course_objective_items_section2')
        # 1. ลบจุดมุ่งหมายที่มีอยู่ทั้งหมดสำหรับ course_id นี้
        cursor.execute("DELETE FROM course_objective_items_section2 WHERE course_id = %s", (course_id,))

        # 2. แทรกจุดมุ่งหมายใหม่จากรายการ
        if course_objectives_list: # แทรกเฉพาะเมื่อรายการไม่ว่างเปล่า
            insert_objective_items_query = """
                INSERT INTO course_objective_items_section2 (course_id, objective_text)
                VALUES (%s, %s)
            """
            # กรองสตริงว่างเปล่าออกจากรายการก่อนแทรก
            filtered_objectives = [obj.strip() for obj in course_objectives_list if obj.strip()]
            
            if filtered_objectives:
                # เตรียมข้อมูลสำหรับการ executemany
                values_to_insert = [(course_id, obj_text) for obj_text in filtered_objectives]
                cursor.executemany(insert_objective_items_query, values_to_insert)

        conn.commit()
        print(f"✅ บันทึกข้อมูล Section 2 (จุดมุ่งหมายและวัตถุประสงค์ในการพัฒนา) เรียบร้อยแล้วสำหรับ course_id: {course_id}")
        return jsonify({"message": "บันทึกข้อมูล Section 2 เรียบร้อยแล้ว", "course_id": course_id}), 200

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการโพสต์ข้อมูล Section 2: {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    except Exception as e:
        conn.rollback()
        print(f"❌ เกิดข้อผิดพลาดที่ไม่คาดคิดระหว่างการโพสต์ข้อมูล Section 2: {e}")
        return jsonify({"message": f"เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- GET Route for Section 3 ---
@app.route('/course/section3', methods=['GET'])
def get_course_section3():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')
    
    if not course_code or not teacher_id:
        return jsonify({"message": "Missing course_code or teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "Course not found"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "Database connection failed"}), 500
    cursor = conn.cursor(dictionary=True, buffered=True)
    
    try:
        # Query for GET route now joins course_hours directly using course_id
        cursor.execute("""
            SELECT 
                s3.course_descriptions,
                s3.consultation_Hours,
                ch.lecture_hours,
                ch.practice_hours,
                ch.self_study_hours
            FROM section3 s3
            JOIN course c ON s3.course_id = c.course_id
            LEFT JOIN course_hours ch ON c.course_id = ch.course_id -- Changed JOIN condition
            WHERE s3.course_id = %s
        """, (course_id,))
        
        result = cursor.fetchone()
        
        if result:
            return jsonify(result)
        else:
            return jsonify({"message": "No section3 data found"}), 404
    except mysql.connector.Error as err:
        print(f"❌ Database error during Section 3 data retrieval (GET): {err}")
        return jsonify({"message": f"Database error: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- POST Route for Section 3 ---
@app.route('/course/section3', methods=['POST'])
def post_course_section3():
    data = request.get_json()

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    course_descriptions = data.get('course_descriptions')
    consultation_hours = data.get('consultation_hours')
    lecture_hours = data.get('lecture_hours')
    practice_hours = data.get('practice_hours')
    self_study_hours = data.get('self_study_hours')

    # Basic validation
    if not all([course_code, teacher_id, course_descriptions, consultation_hours,
                lecture_hours, practice_hours, self_study_hours]):
        return jsonify({"message": "Missing one or more required fields for Section 3"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "Course not found"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "Database connection failed"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # --- Handle course_hours (Updated for One-to-One relationship) ---
        # Check if a record for this course_id exists in course_hours
        cursor.execute("SELECT course_id FROM course_hours WHERE course_id = %s", (course_id,))
        existing_course_hours_entry = cursor.fetchone()

        if existing_course_hours_entry:
            # If it exists, update that record
            update_course_hours_query = """
                UPDATE course_hours
                SET lecture_hours = %s, practice_hours = %s, self_study_hours = %s
                WHERE course_id = %s
            """
            cursor.execute(update_course_hours_query, (lecture_hours, practice_hours, self_study_hours, course_id))
            print(f"✅ Updated existing course_hours for course_id: {course_id}")
        else:
            # If it doesn't exist, insert a new record
            insert_course_hours_query = """
                INSERT INTO course_hours (course_id, lecture_hours, practice_hours, self_study_hours)
                VALUES (%s, %s, %s, %s)
            """
            cursor.execute(insert_course_hours_query, (course_id, lecture_hours, practice_hours, self_study_hours))
            print(f"✅ Inserted new course_hours for course_id: {course_id}")

        # --- Handle section3 data (remains the same) ---
        cursor.execute("SELECT section3_id FROM section3 WHERE course_id = %s", (course_id,))
        existing_section3_entry = cursor.fetchone()

        if existing_section3_entry:
            update_section3_query = """
                UPDATE section3
                SET course_descriptions = %s, consultation_Hours = %s
                WHERE course_id = %s
            """
            cursor.execute(update_section3_query, (course_descriptions, consultation_hours, course_id))
            print(f"✅ Updated existing section3 for course_id: {course_id}")
        else:
            insert_section3_query = """
                INSERT INTO section3 (course_id, course_descriptions, consultation_Hours)
                VALUES (%s, %s, %s)
            """
            cursor.execute(insert_section3_query, (course_id, course_descriptions, consultation_hours))
            print(f"✅ Inserted new section3 for course_id: {course_id}")

        conn.commit()
        return jsonify({"message": "Section 3 data saved successfully", "course_id": course_id}), 200

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"❌ Database error during POSTing Section 3 data: {err}")
        return jsonify({"message": f"Database error: {err}"}), 500
    except Exception as e:
        conn.rollback()
        print(f"❌ An unexpected error occurred during POSTing Section 3 data: {e}")
        return jsonify({"message": f"An unexpected error occurred: {e}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- เส้นทาง GET สำหรับ Section 4 ---
@app.route('/course/section4', methods=['GET'])
def get_course_section4():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')
    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    response_data = {
        "teaching_methods": [],
        "assessment_methods": []
    }
    
    try:
        # ดึงรายการ teaching methods
        cursor.execute("SELECT content FROM teaching_method_items_section4 WHERE course_id = %s ORDER BY item_id", (course_id,))
        teaching_methods = cursor.fetchall()
        response_data["teaching_methods"] = [item["content"] for item in teaching_methods]

        # ดึงรายการ assessment methods
        cursor.execute("SELECT content FROM assessment_method_items_section4 WHERE course_id = %s ORDER BY item_id", (course_id,))
        assessment_methods = cursor.fetchall()
        response_data["assessment_methods"] = [item["content"] for item in assessment_methods]

        return jsonify(response_data)
    except mysql.connector.Error as err:
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการดึงข้อมูล Section 4 (GET): {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- เส้นทาง POST สำหรับ Section 4 ---
@app.route('/course/section4', methods=['POST'])
def post_course_section4():
    data = request.get_json()

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    
    # คาดหวังว่า teaching_methods และ assessment_methods จะเป็นรายการของสตริง
    teaching_methods_list = data.get('teaching_methods', [])
    assessment_methods_list = data.get('assessment_methods', [])

    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # ตรวจสอบให้แน่ใจว่ามีรายการในตาราง section4 หลักสำหรับ course_id นี้
        cursor.execute("SELECT section4_id FROM section4 WHERE course_id = %s", (course_id,))
        existing_section4_entry = cursor.fetchone()

        if existing_section4_entry:
            print(f"✅ ตรวจพบรายการ section4 ที่มีอยู่สำหรับ course_id: {course_id}")
        else:
            insert_section4_query = """
                INSERT INTO section4 (course_id)
                VALUES (%s)
            """
            cursor.execute(insert_section4_query, (course_id,))
            print(f"✅ แทรกรายการ section4 ใหม่สำหรับ course_id: {course_id} เรียบร้อยแล้ว")


        # จัดการ teaching_method_items_section4
        cursor.execute("DELETE FROM teaching_method_items_section4 WHERE course_id = %s", (course_id,))
        if teaching_methods_list:
            filtered_items = [item.strip() for item in teaching_methods_list if item.strip()]
            if filtered_items:
                values_to_insert = [(course_id, item_content) for item_content in filtered_items]
                cursor.executemany("INSERT INTO teaching_method_items_section4 (course_id, content) VALUES (%s, %s)", values_to_insert)

        # จัดการ assessment_method_items_section4
        cursor.execute("DELETE FROM assessment_method_items_section4 WHERE course_id = %s", (course_id,))
        if assessment_methods_list:
            filtered_items = [item.strip() for item in assessment_methods_list if item.strip()]
            if filtered_items:
                values_to_insert = [(course_id, item_content) for item_content in filtered_items]
                cursor.executemany("INSERT INTO assessment_method_items_section4 (course_id, content) VALUES (%s, %s)", values_to_insert)

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Section 4 เรียบร้อยแล้ว", "course_id": course_id}), 200

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการโพสต์ข้อมูล Section 4: {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    except Exception as e:
        conn.rollback()
        print(f"❌ เกิดข้อผิดพลาดที่ไม่คาดคิดระหว่างการโพสต์ข้อมูล Section 4: {e}")
        return jsonify({"message": f"เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}"}), 500
    finally:
        cursor.close()
        conn.close()
    
# --- เส้นทาง GET สำหรับ Section 5 ---
@app.route('/course/section5', methods=['GET'])
def get_course_section5():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')
    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    response_data = {
        "teaching_plan": [],
        "assessment_plan": []
    }
    
    try:
        # ดึงข้อมูลแผนการสอน
        cursor.execute("""
            SELECT 
                week_number, 
                topic_description, 
                total_hours, 
                activity_performed, 
                instructor_name
            FROM teaching_plan_items_section5 
            WHERE course_id = %s
            ORDER BY item_id
        """, (course_id,))
        teaching_plan_items = cursor.fetchall()
        
        # Mapping to frontend structure
        response_data["teaching_plan"] = [
            {
                "week": item["week_number"],
                "topic": item["topic_description"],
                "hours": item["total_hours"],
                "activities": item["activity_performed"],
                "instructor": item["instructor_name"]
            } for item in teaching_plan_items
        ]

        # ดึงข้อมูลแผนการประเมินผล
        cursor.execute("""
            SELECT 
                activity_order, 
                learning_outcome_text, 
                evaluation_method, 
                assessment_week, 
                assessment_weight
            FROM assessment_plan_items_section5 
            WHERE course_id = %s
            ORDER BY item_id
        """, (course_id,))
        assessment_plan_items = cursor.fetchall()

        # Mapping to frontend structure
        response_data["assessment_plan"] = [
            {
                "activity": item["activity_order"],
                "learningOutcome": item["learning_outcome_text"],
                "evaluationMethod": item["evaluation_method"],
                "evaluationWeek": item["assessment_week"],
                "evaluationWeight": item["assessment_weight"]
            } for item in assessment_plan_items
        ]

        return jsonify(response_data)
    except mysql.connector.Error as err:
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการดึงข้อมูล Section 5 (GET): {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- เส้นทาง POST สำหรับ Section 5 ---
@app.route('/course/section5', methods=['POST'])
def post_course_section5():
    data = request.get_json()

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    
    teaching_plan_list = data.get('teaching_plan', [])
    assessment_plan_list = data.get('assessment_plan', [])

    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. จัดการ teaching_plan_items_section5
        cursor.execute("DELETE FROM teaching_plan_items_section5 WHERE course_id = %s", (course_id,))
        if teaching_plan_list:
            insert_teaching_plan_query = """
                INSERT INTO teaching_plan_items_section5 
                    (course_id, week_number, topic_description, total_hours, activity_performed, instructor_name)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            values_to_insert = []
            for item in teaching_plan_list:
                # Ensure values are strings and strip whitespace
                week = str(item.get('week_number', '')).strip()
                topic = str(item.get('teaching_plan_description', '')).strip()
                hours = str(item.get('total_hours', '')).strip()
                activities = str(item.get('activity_performed', '')).strip()
                instructor = str(item.get('instructor_name', '')).strip()

                # Only insert if essential fields are not empty after stripping
                if week and topic and hours and activities and instructor:
                    values_to_insert.append((course_id, week, topic, hours, activities, instructor))
            
            if values_to_insert:
                cursor.executemany(insert_teaching_plan_query, values_to_insert)
                print(f"✅ แทรก {len(values_to_insert)} รายการ teaching_plan_items_section5 สำหรับ course_id: {course_id} เรียบร้อยแล้ว")

        # 2. จัดการ assessment_plan_items_section5
        cursor.execute("DELETE FROM assessment_plan_items_section5 WHERE course_id = %s", (course_id,))
        if assessment_plan_list:
            insert_assessment_plan_query = """
                INSERT INTO assessment_plan_items_section5 
                    (course_id, activity_order, learning_outcome_text, evaluation_method, assessment_week, assessment_weight)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            values_to_insert = []
            for item in assessment_plan_list:
                # Ensure values are strings and strip whitespace
                activity = str(item.get('activity_order', '')).strip()
                learning_outcome = str(item.get('learning_outcome_text', '')).strip() # แก้ไขตรงนี้
                evaluation_method = str(item.get('evaluation_method', '')).strip()
                assessment_week = str(item.get('assessment_week', '')).strip()
                assessment_weight = str(item.get('assessment_weight', '')).strip()

                # Only insert if essential fields are not empty after stripping
                if activity and learning_outcome and evaluation_method and assessment_week and assessment_weight:
                    values_to_insert.append((course_id, activity, learning_outcome, evaluation_method, assessment_week, assessment_weight))
            
            if values_to_insert:
                cursor.executemany(insert_assessment_plan_query, values_to_insert)
                print(f"✅ แทรก {len(values_to_insert)} รายการ assessment_plan_items_section5 สำหรับ course_id: {course_id} เรียบร้อยแล้ว")

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Section 5 เรียบร้อยแล้ว", "course_id": course_id}), 200

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการโพสต์ข้อมูล Section 5: {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    except Exception as e:
        conn.rollback()
        print(f"❌ เกิดข้อผิดพลาดที่ไม่คาดคิดระหว่างการโพสต์ข้อมูล Section 5: {e}")
        return jsonify({"message": f"เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- GET Route สำหรับ Section 6 ---
@app.route('/course/section6', methods=['GET'])
def get_course_section6():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')
    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True) # ใช้ buffered cursor สำหรับ GET

    response_data = {
        "primary_Textbook": [],
        "important_Documents_Info": []
    }
    
    try:
        # ดึงเอกสารตำราหลักจากตารางใหม่
        cursor.execute("SELECT textbook_content FROM primary_textbook_items_section6 WHERE course_id = %s ORDER BY primary_textbook_item_id", (course_id,))
        primary_textbooks = cursor.fetchall()
        response_data["primary_Textbook"] = [item["textbook_content"] for item in primary_textbooks]

        # ดึงเอกสารสำคัญจากตารางใหม่
        cursor.execute("SELECT document_content FROM important_document_items_section6 WHERE course_id = %s ORDER BY important_document_item_id", (course_id,))
        important_documents = cursor.fetchall()
        response_data["important_Documents_Info"] = [item["document_content"] for item in important_documents]

        return jsonify(response_data)
    except mysql.connector.Error as err:
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการดึงข้อมูล Section 6 (GET): {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- POST Route สำหรับ Section 6 ---
@app.route('/course/section6', methods=['POST'])
def post_course_section6():
    data = request.get_json()

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    # คาดหวังว่าเป็นรายการ (list) จาก frontend
    primary_textbook_list = data.get('primary_Textbook', [])
    important_documents_list = data.get('important_Documents_Info', [])

    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # ตรวจสอบให้แน่ใจว่ามีรายการในตาราง section6 หลักสำหรับ course_id นี้
        # (แม้ว่าคอลัมน์ primary_Textbook และ important_Documents_Info จะถูกย้ายไปแล้ว)
        cursor.execute("SELECT section6_id FROM section6 WHERE course_id = %s", (course_id,))
        existing_section6_entry = cursor.fetchone()

        if existing_section6_entry:
            # หากมีอยู่ ไม่จำเป็นต้องอัปเดตคอลัมน์ primary_Textbook หรือ important_Documents_Info ใน section6 อีกต่อไป
            # เนื่องจากข้อมูลเหล่านี้ถูกจัดการในตารางย่อยแล้ว
            print(f"✅ ตรวจพบรายการ section6 ที่มีอยู่สำหรับ course_id: {course_id}")
        else:
            # หากไม่มี ให้แทรกรายการใหม่ลงใน section6 (เฉพาะ course_id)
            insert_section6_query = """
                INSERT INTO section6 (course_id)
                VALUES (%s)
            """
            cursor.execute(insert_section6_query, (course_id,))

        # จัดการ primary_textbook_items_section6
        # 1. ลบเอกสารตำราหลักที่มีอยู่ทั้งหมดสำหรับ course_id นี้
        cursor.execute("DELETE FROM primary_textbook_items_section6 WHERE course_id = %s", (course_id,))

        # 2. แทรกเอกสารตำราหลักใหม่จากรายการ
        if primary_textbook_list:
            insert_primary_textbook_query = """
                INSERT INTO primary_textbook_items_section6 (course_id, textbook_content)
                VALUES (%s, %s)
            """
            filtered_textbooks = [item.strip() for item in primary_textbook_list if item.strip()]
            if filtered_textbooks:
                values_to_insert = [(course_id, textbook_text) for textbook_text in filtered_textbooks]
                cursor.executemany(insert_primary_textbook_query, values_to_insert)

        # จัดการ important_document_items_section6
        # 1. ลบเอกสารสำคัญที่มีอยู่ทั้งหมดสำหรับ course_id นี้
        cursor.execute("DELETE FROM important_document_items_section6 WHERE course_id = %s", (course_id,))

        # 2. แทรกเอกสารสำคัญใหม่จากรายการ
        if important_documents_list:
            insert_important_document_query = """
                INSERT INTO important_document_items_section6 (course_id, document_content)
                VALUES (%s, %s)
            """
            filtered_documents = [item.strip() for item in important_documents_list if item.strip()]
            if filtered_documents:
                values_to_insert = [(course_id, document_text) for document_text in filtered_documents]
                cursor.executemany(insert_important_document_query, values_to_insert)

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Section 6 เรียบร้อยแล้ว", "course_id": course_id}), 200

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการโพสต์ข้อมูล Section 6: {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    except Exception as e:
        conn.rollback()
        print(f"❌ เกิดข้อผิดพลาดที่ไม่คาดคิดระหว่างการโพสต์ข้อมูล Section 6: {e}")
        return jsonify({"message": f"เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- GET Route สำหรับ Section 7 ---
@app.route('/course/section7', methods=['GET'])
def get_course_section7():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')
    if not course_code or not teacher_id:
        return jsonify({"message": "ขาด course_code หรือ teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True) # ใช้ buffered cursor สำหรับ GET

    response_data = {
        "student_evaluation_strategy": [],
        "teaching_evaluation_strategy": [],
        "teaching_improvement": [],
        "student_achievement_review": [],
        "course_improvement_plan": "" # อันนี้เป็นรายการเดียว
    }
    
    try:
        # ดึง course_improvement_plan จากตาราง section7 หลัก
        cursor.execute("SELECT course_improvement_plan FROM section7 WHERE course_id = %s", (course_id,))
        section7_main_data = cursor.fetchone()
        if section7_main_data:
            response_data["course_improvement_plan"] = section7_main_data["course_improvement_plan"] or ""

        # ดึงรายการ student_evaluation_strategy_items
        cursor.execute("SELECT content FROM student_evaluation_strategy_items_section7 WHERE course_id = %s ORDER BY item_id", (course_id,))
        items = cursor.fetchall()
        response_data["student_evaluation_strategy"] = [item["content"] for item in items]

        # ดึงรายการ teaching_evaluation_strategy_items
        cursor.execute("SELECT content FROM teaching_evaluation_strategy_items_section7 WHERE course_id = %s ORDER BY item_id", (course_id,))
        items = cursor.fetchall()
        response_data["teaching_evaluation_strategy"] = [item["content"] for item in items]

        # ดึงรายการ teaching_improvement_items
        cursor.execute("SELECT content FROM teaching_improvement_items_section7 WHERE course_id = %s ORDER BY item_id", (course_id,))
        items = cursor.fetchall()
        response_data["teaching_improvement"] = [item["content"] for item in items]

        # ดึงรายการ student_achievement_review_items
        cursor.execute("SELECT content FROM student_achievement_review_items_section7 WHERE course_id = %s ORDER BY item_id", (course_id,))
        items = cursor.fetchall()
        response_data["student_achievement_review"] = [item["content"] for item in items]

        return jsonify(response_data)
    except mysql.connector.Error as err:
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการดึงข้อมูล Section 7 (GET): {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานข้อมูล: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- POST Route สำหรับ Section 7 ---
@app.route('/course/section7', methods=['POST'])
def post_course_section7():
    data = request.get_json()

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    
    # ข้อมูลที่เป็นรายการ (list) จาก frontend
    student_evaluation_strategy_list = data.get('student_evaluation_strategy', [])
    teaching_evaluation_strategy_list = data.get('teaching_evaluation_strategy', [])
    teaching_improvement_list = data.get('teaching_improvement', [])
    student_achievement_review_list = data.get('student_achievement_review', [])
    
    # ข้อมูลที่เป็นรายการเดียว (string) จาก frontend
    course_improvement_plan = data.get('course_improvement_plan')

    if not course_code or not teacher_id or course_improvement_plan is None:
        return jsonify({"message": "ขาด course_code, teacher_id, หรือ course_improvement_plan"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชา"}), 404

    conn = create_db_connection()
    if not conn:
        return jsonify({"message": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500
    cursor = conn.cursor(dictionary=True)

    try:
        # ตรวจสอบให้แน่ใจว่ามีรายการในตาราง section7 หลักสำหรับ course_id นี้
        cursor.execute("SELECT section7_id FROM section7 WHERE course_id = %s", (course_id,))
        existing_section7_entry = cursor.fetchone()

        if existing_section7_entry:
            # หากมีอยู่ ให้อัปเดต course_improvement_plan เท่านั้น
            update_section7_query = """
                UPDATE section7
                SET course_improvement_plan = %s
                WHERE course_id = %s
            """
            cursor.execute(update_section7_query, (course_improvement_plan, course_id))
            print(f"✅ อัปเดตรายการ section7 ที่มีอยู่สำหรับ course_id: {course_id} (อัปเดตแผนการปรับปรุง) เรียบร้อยแล้ว")
        else:
            # หากไม่มี ให้แทรกรายการใหม่ลงใน section7 (เฉพาะ course_id และ course_improvement_plan)
            insert_section7_query = """
                INSERT INTO section7 (course_id, course_improvement_plan)
                VALUES (%s, %s)
            """
            cursor.execute(insert_section7_query, (course_id, course_improvement_plan))

        # จัดการ student_evaluation_strategy_items_section7
        cursor.execute("DELETE FROM student_evaluation_strategy_items_section7 WHERE course_id = %s", (course_id,))
        if student_evaluation_strategy_list:
            filtered_items = [item.strip() for item in student_evaluation_strategy_list if item.strip()]
            if filtered_items:
                values_to_insert = [(course_id, item_content) for item_content in filtered_items]
                cursor.executemany("INSERT INTO student_evaluation_strategy_items_section7 (course_id, content) VALUES (%s, %s)", values_to_insert)

        # จัดการ teaching_evaluation_strategy_items_section7
        cursor.execute("DELETE FROM teaching_evaluation_strategy_items_section7 WHERE course_id = %s", (course_id,))
        if teaching_evaluation_strategy_list:
            filtered_items = [item.strip() for item in teaching_evaluation_strategy_list if item.strip()]
            if filtered_items:
                values_to_insert = [(course_id, item_content) for item_content in filtered_items]
                cursor.executemany("INSERT INTO teaching_evaluation_strategy_items_section7 (course_id, content) VALUES (%s, %s)", values_to_insert)

        # จัดการ teaching_improvement_items_section7
        cursor.execute("DELETE FROM teaching_improvement_items_section7 WHERE course_id = %s", (course_id,))
        if teaching_improvement_list:
            filtered_items = [item.strip() for item in teaching_improvement_list if item.strip()]
            if filtered_items:
                values_to_insert = [(course_id, item_content) for item_content in filtered_items]
                cursor.executemany("INSERT INTO teaching_improvement_items_section7 (course_id, content) VALUES (%s, %s)", values_to_insert)

        # จัดการ student_achievement_review_items_section7
        cursor.execute("DELETE FROM student_achievement_review_items_section7 WHERE course_id = %s", (course_id,))
        if student_achievement_review_list:
            filtered_items = [item.strip() for item in student_achievement_review_list if item.strip()]
            if filtered_items:
                values_to_insert = [(course_id, item_content) for item_content in filtered_items]
                cursor.executemany("INSERT INTO student_achievement_review_items_section7 (course_id, content) VALUES (%s, %s)", values_to_insert)

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Section 7 เรียบร้อยแล้ว", "course_id": course_id}), 200

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"❌ ข้อผิดพลาดฐานข้อมูลระหว่างการโพสต์ข้อมูล Section 7: {err}")
        return jsonify({"message": f"ข้อผิดพลาดฐานฐานข้อมูล: {err}"}), 500
    except Exception as e:
        conn.rollback()
        print(f"❌ เกิดข้อผิดพลาดที่ไม่คาดคิดระหว่างการโพสต์ข้อมูล Section 7: {e}")
        return jsonify({"message": f"เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa4/section1', methods=['GET', 'POST'])
def manage_course_mqa4_section1():
    if request.method == 'GET':
        # Handle GET request: ดึงข้อมูลจากฐานข้อมูล
        course_code = request.args.get('course_code')
        teacher_id = request.args.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)

        # ตรวจสอบว่า course_code และ teacher_id นี้มีในฐานข้อมูลหรือไม่
        cursor.execute("SELECT * FROM course WHERE course_code = %s AND teacher_id = %s", (course_code, teacher_id))
        course_check = cursor.fetchone()

        if not course_check:
            cursor.close()
            conn.close()
            return jsonify({"message": "Course not found"}), 404

        # อัปเดตเวลา last_updated
        cursor.execute(
            "UPDATE course SET last_updated = NOW() WHERE course_code = %s AND teacher_id = %s",
            (course_code, teacher_id)
        )
        conn.commit()

        # ดึงข้อมูลที่ต้องการจาก course, curriculum และ users
        query = """
            SELECT c.course_code,
                   c.course_name,
                   c.credit_details,
                   cur.curriculum_detail,
                   CONCAT(u.firstname, ' ', u.surname) AS teacher_name,
                   c.semester,
                   c.last_updated
            FROM course c
            JOIN curriculum cur ON c.curriculum_id = cur.curriculum_id
            JOIN users u ON c.teacher_id = u.teacher_id
            WHERE c.course_code = %s AND c.teacher_id = %s
        """
        cursor.execute(query, (course_code, teacher_id))
        course = cursor.fetchone()
        cursor.close()
        conn.close()

        if course and course["last_updated"]:
            course["last_updated"] = convert_datetime_to_thai(course["last_updated"])

        return jsonify(course or {"message": "Course details not found"}), 200

    elif request.method == 'POST':
        # Handle POST request: อัปเดตหรือเพิ่มข้อมูล
        data = request.json
        course_code = data.get('course_code')
        teacher_id = data.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_name = data.get('course_name')
        credit_details = data.get('credit_details')
        curriculum_detail = data.get('curriculum_detail')
        semester = data.get('semester')

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)

        try:
            # ตรวจสอบว่ามี course นี้ในฐานข้อมูลหรือไม่
            cursor.execute("SELECT * FROM course WHERE course_code = %s AND teacher_id = %s", (course_code, teacher_id))
            course = cursor.fetchone()

            if not course:
                return jsonify({"message": "Course not found"}), 404

            # ดึง curriculum_id จาก curriculum_detail
            cursor.execute("SELECT curriculum_id FROM curriculum WHERE curriculum_detail = %s", (curriculum_detail,))
            curriculum = cursor.fetchone()

            if not curriculum:
                return jsonify({"message": f"Curriculum detail '{curriculum_detail}' not found in the database"}), 404
            curriculum_id = curriculum['curriculum_id']

            # อัปเดตข้อมูลในตาราง `course`
            cursor.execute("""
                UPDATE course
                SET course_name = %s,
                    credit_details = %s,
                    curriculum_id = %s,
                    semester = %s,
                    last_updated = NOW()
                WHERE course_code = %s AND teacher_id = %s
            """, (course_name, credit_details, curriculum_id, semester, course_code, teacher_id))

            conn.commit()

            # ตอนนี้ทำการเพิ่มข้อมูลใน `section1_mqa4` ถ้ายังไม่มีข้อมูล
            course_id = course['course_id']
            cursor.execute("SELECT * FROM section1_mqa4 WHERE course_id = %s", (course_id,))
            section1_record = cursor.fetchone()

            if not section1_record:
                cursor.execute("""
                    INSERT INTO section1_mqa4 (course_id)
                    VALUES (%s)
                """, (course_id,))

            conn.commit()

            return jsonify({"message": "Section1_mqa4 updated successfully"}), 200
        except Exception as e:
            conn.rollback()
            return jsonify({"message": f"Error updating section1_mqa4: {str(e)}"}), 500
        finally:
            cursor.close()
            conn.close()

@app.route('/course_mqa4/section2', methods=['GET', 'POST'])
def handle_section2_crud():
    """
    จัดการการเรียกใช้ API สำหรับ section2_mqa4 (GET, POST สำหรับ Create/Update/Delete)
    - GET: ดึงข้อมูล section2_mqa4 ทั้งหมด (รองรับการกรองด้วย course_code และ teacher_id)
    - POST: เพิ่ม, อัปเดต หรือลบรายการ section2_mqa4
    """
    conn = create_db_connection()
    if conn is None:
        return jsonify({"error": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

    cursor = conn.cursor(dictionary=True) # ใช้ dictionary cursor สำหรับ GET
    cursor_non_dict = conn.cursor() # ใช้ non-dictionary cursor สำหรับ CUD (เพื่อ lastrowid)

    if request.method == 'GET':
        # ดึงข้อมูล section2_mqa4 ทั้งหมด หรือตาม course_code/teacher_id
        course_code = request.args.get('course_code')
        teacher_id = request.args.get('teacher_id')
        section2_id = request.args.get('section2_id') # เพิ่มการดึงตาม section2_id ด้วย GET

        query = "SELECT * FROM section2_mqa4"
        params = []
        conditions = []
        
        # ตรวจสอบและดึง course_id หากมี course_code และ teacher_id
        current_course_id = None
        if course_code and teacher_id:
            current_course_id = get_course_id(course_code, teacher_id)
            if not current_course_id:
                return jsonify({"message": "ไม่พบรายวิชาสำหรับ course_code และ teacher_id ที่ระบุ"}), 404
            conditions.append("course_id = %s")
            params.append(current_course_id)
        elif (course_code and not teacher_id) or (not course_code and teacher_id):
            return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id' ให้ครบถ้วนหากไม่ระบุ 'section2_id'"}), 400

        if section2_id:
            conditions.append("section2_id = %s")
            params.append(section2_id)
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        try:
            cursor.execute(query, params)
            if section2_id: # ถ้าค้นหาด้วย ID ให้คืนค่าเดียว
                section2_data = cursor.fetchone()
            else: # ถ้าค้นหาทั้งหมด/ด้วย course_id ให้คืนค่าทั้งหมด
                section2_data = cursor.fetchall()

            if section2_data:
                return jsonify(section2_data), 200
            else:
                return jsonify({"message": "ไม่พบข้อมูล Section2 สำหรับเงื่อนไขที่ระบุ"}), 404
        except mysql.connector.Error as err:
            traceback.print_exc() # ใช้ traceback.print_exc() แทน print(f"ข้อผิดพลาดในการดึงข้อมูล Section2: {err}")
            return jsonify({"error": "ไม่สามารถดึงข้อมูล Section2 ได้"}), 500
        finally:
            cursor.close()
            conn.close()

    elif request.method == 'POST':
        # เพิ่ม, อัปเดต หรือลบรายการ section2_mqa4
        data = request.get_json()

        action = data.get('action') # ใช้ 'action' เพื่อระบุการลบ
        section2_id_from_payload = data.get('section2_id') # ID สำหรับการอัปเดตหรือลบ

        if action == "delete":
            # ลบข้อมูล Section2
            if not section2_id_from_payload:
                return jsonify({"error": "ขาด 'section2_id' สำหรับการลบ"}), 400

            query = "DELETE FROM section2_mqa4 WHERE section2_id = %s"
            try:
                cursor_non_dict.execute(query, (section2_id_from_payload,))
                conn.commit()
                if cursor_non_dict.rowcount > 0:
                    return jsonify({"message": "ลบ Section2 สำเร็จ"}), 200
                else:
                    return jsonify({"message": "ไม่พบ Section2 ที่ต้องการลบ"}), 404
            except mysql.connector.Error as err:
                conn.rollback()
                traceback.print_exc() # ใช้ traceback.print_exc() แทน print(f"ข้อผิดพลาดในการลบ Section2: {err}")
                return jsonify({"error": f"ไม่สามารถลบ Section2 ได้: {str(err)}"}), 500
            finally:
                cursor_non_dict.close()
                conn.close()
        else:
            # เพิ่มหรืออัปเดตข้อมูล Section2 (upsert logic)
            course_code = data.get('course_code')
            teacher_id = data.get('teacher_id')
            objective_value = data.get('objective')

            if not course_code or not teacher_id:
                return jsonify({"error": "ขาด 'course_code' หรือ 'teacher_id' ในเนื้อหาคำขอ"}), 400
            if objective_value is None:
                return jsonify({"error": "ขาด 'objective' ในเนื้อหาคำขอ"}), 400

            # ดึง course_id ภายในฟังก์ชันนี้
            course_id = get_course_id(course_code, teacher_id)
            if not course_id:
                return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

            section2_id = None
            if section2_id_from_payload: # ถ้ามีการระบุ section2_id มาใน payload ให้ลองค้นหา
                cursor_non_dict.execute("SELECT section2_id FROM section2_mqa4 WHERE section2_id = %s", (section2_id_from_payload,))
                existing_section = cursor_non_dict.fetchone()
                if existing_section:
                    section2_id = existing_section[0]

            try:
                if section2_id:
                    # อัปเดตข้อมูล Section2 ที่มีอยู่
                    cursor_non_dict.execute("""
                        UPDATE section2_mqa4 SET
                            objective = %s,
                            course_id = %s 
                        WHERE section2_id = %s
                    """, (
                        objective_value,
                        course_id,
                        section2_id
                    ))
                    message = "อัปเดต Section2 สำเร็จ"
                    status_code = 200
                else:
                    # เพิ่มข้อมูล Section2 ใหม่ (หรืออัปเดตถ้า course_id ซ้ำ)
                    # ตรวจสอบว่ามี objective สำหรับ course_id นี้อยู่แล้วหรือไม่
                    cursor_non_dict.execute("SELECT section2_id FROM section2_mqa4 WHERE course_id = %s", (course_id,))
                    existing_section_by_course = cursor_non_dict.fetchone()

                    if existing_section_by_course:
                        section2_id = existing_section_by_course[0]
                        cursor_non_dict.execute("""
                            UPDATE section2_mqa4 SET
                                objective = %s
                            WHERE section2_id = %s
                        """, (
                            objective_value,
                            section2_id
                        ))
                        message = "อัปเดต Section2 สำเร็จ (เนื่องจาก Course ID ซ้ำ)"
                        status_code = 200
                    else:
                        cursor_non_dict.execute("""
                            INSERT INTO section2_mqa4 (
                                course_id, objective
                            ) VALUES (%s, %s)
                        """, (
                            course_id,
                            objective_value
                        ))
                        section2_id = cursor_non_dict.lastrowid
                        message = "เพิ่ม Section2 สำเร็จ"
                        status_code = 201

                conn.commit()
                return jsonify({"message": message, "section2_id": section2_id}), status_code

            except mysql.connector.Error as err:
                conn.rollback()
                traceback.print_exc() # ใช้ traceback.print_exc() แทน print(f"ข้อผิดพลาดในการบันทึกข้อมูล Section2: {err}")
                return jsonify({"error": f"ไม่สามารถบันทึกข้อมูล Section2 ได้: {str(err)}"}), 500
            finally:
                cursor_non_dict.close()
                conn.close()

# --- API Endpoints สำหรับ goal_sec2mqa4 ---

@app.route('/course_mqa4/section2/goal', methods=['GET', 'POST'])
def handle_goal_crud():
    """
    จัดการการเรียกใช้ API สำหรับ goal_sec2mqa4 (GET, POST สำหรับ Create/Update/Delete)
    - GET: ดึงข้อมูล goal_sec2mqa4 ทั้งหมด (รองรับการกรองด้วย section2_id, course_id, goal_id, course_code และ teacher_id)
    - POST: เพิ่ม, อัปเดต หรือลบรายการ goal_sec2mqa4
    """
    conn = create_db_connection()
    if conn is None:
        return jsonify({"error": "การเชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor_non_dict = conn.cursor()

    if request.method == 'GET':
        # ดึงข้อมูล goal_sec2mqa4 ทั้งหมด หรือตามเงื่อนไข
        section2_id = request.args.get('section2_id')
        course_id = request.args.get('course_id')
        goal_id = request.args.get('goal_id')
        course_code = request.args.get('course_code') 
        teacher_id = request.args.get('teacher_id') 

        query = "SELECT * FROM goal_sec2mqa4"
        params = []
        conditions = []

        if goal_id:
            conditions.append("goal_id = %s")
            params.append(goal_id)
        if section2_id:
            conditions.append("section2_id = %s")
            params.append(section2_id)
        
        # ถ้าไม่มี course_id แต่มี course_code และ teacher_id ให้หา course_id ก่อน
        current_course_id = course_id 
        if not current_course_id and course_code and teacher_id:
            current_course_id = get_course_id(course_code, teacher_id)
            if not current_course_id:
                return jsonify({"message": "ไม่พบรายวิชาสำหรับ course_code และ teacher_id ที่ระบุ"}), 404
        
        if current_course_id: 
            conditions.append("course_id = %s")
            params.append(current_course_id)
        elif (course_code and not teacher_id) or (not course_code and teacher_id):
            return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id' ให้ครบถ้วนหากไม่ระบุ 'course_id' หรือ 'section2_id' หรือ 'goal_id'"}), 400


        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        try:
            cursor.execute(query, params)
            if goal_id: # ถ้าค้นหาด้วย ID ให้คืนค่าเดียว
                goals_data = cursor.fetchone()
            else: # ถ้าค้นหาทั้งหมด/ด้วย section2_id/course_id ให้คืนค่าทั้งหมด
                goals_data = cursor.fetchall()

            if goals_data:
                return jsonify(goals_data), 200
            else:
                return jsonify({"message": "ไม่พบข้อมูล Goal สำหรับเงื่อนไขที่ระบุ"}), 404
        except mysql.connector.Error as err:
            traceback.print_exc() # ใช้ traceback.print_exc() แทน print(f"ข้อผิดพลาดในการดึงข้อมูลเป้าหมาย: {err}")
            return jsonify({"error": "ไม่สามารถดึงข้อมูลเป้าหมายได้"}), 500
        finally:
            cursor.close()
            conn.close()

    elif request.method == 'POST':
        # เพิ่ม, อัปเดต หรือลบรายการ goal_sec2mqa4
        data = request.get_json()

        action = data.get('action') # ใช้ 'action' เพื่อระบุการลบ
        goal_id_from_payload = data.get('goal_id') # ID สำหรับการอัปเดตหรือลบ

        if action == "delete":
            # ลบข้อมูล Goal
            if not goal_id_from_payload:
                return jsonify({"error": "ขาด 'goal_id' สำหรับการลบ"}), 400

            query = "DELETE FROM goal_sec2mqa4 WHERE goal_id = %s"
            try:
                cursor_non_dict.execute(query, (goal_id_from_payload,))
                conn.commit()
                if cursor_non_dict.rowcount > 0:
                    return jsonify({"message": "ลบเป้าหมายสำเร็จ"}), 200
                else:
                    return jsonify({"message": "ไม่พบเป้าหมายที่ต้องการลบ"}), 404
            except mysql.connector.Error as err:
                conn.rollback()
                traceback.print_exc() # ใช้ traceback.print_exc() แทน print(f"ข้อผิดพลาดในการลบเป้าหมาย: {err}")
                return jsonify({"error": f"ไม่สามารถลบเป้าหมายได้: {str(err)}"}), 500
            finally:
                cursor_non_dict.close()
                conn.close()
        else:
            # เพิ่มหรืออัปเดตข้อมูล Goal
            goal_objective = data.get('goal_objective')
            section2_id = data.get('section2_id')
            course_id = data.get('course_id') # รับ course_id โดยตรงจาก payload

            # หาก course_id ไม่ได้ส่งมาใน payload แต่มี course_code และ teacher_id ให้หา course_id
            if not course_id and data.get('course_code') and data.get('teacher_id'):
                course_id = get_course_id(data.get('course_code'), data.get('teacher_id'))
                if not course_id:
                    return jsonify({"error": "ไม่พบรายวิชาสำหรับ course_code และ teacher_id ที่ระบุ"}), 404

            if not all([goal_objective, section2_id, course_id]):
                return jsonify({"error": "ขาด 'goal_objective', 'section2_id' หรือ 'course_id' ในเนื้อหาคำขอ"}), 400

            goal_id = None
            if goal_id_from_payload: # ถ้ามีการระบุ goal_id มาใน payload ให้ลองค้นหา
                cursor_non_dict.execute("SELECT goal_id FROM goal_sec2mqa4 WHERE goal_id = %s", (goal_id_from_payload,))
                existing_goal = cursor_non_dict.fetchone()
                if existing_goal:
                    goal_id = existing_goal[0]

            try:
                if goal_id:
                    # อัปเดตข้อมูล Goal ที่มีอยู่
                    cursor_non_dict.execute("""
                        UPDATE goal_sec2mqa4 SET
                            goal_objective = %s,
                            section2_id = %s,
                            course_id = %s
                        WHERE goal_id = %s
                    """, (
                        goal_objective,
                        section2_id,
                        course_id,
                        goal_id
                    ))
                    message = "อัปเดตเป้าหมายสำเร็จ"
                    status_code = 200
                else:
                    # เพิ่มข้อมูล Goal ใหม่
                    cursor_non_dict.execute("""
                        INSERT INTO goal_sec2mqa4 (goal_objective, section2_id, course_id)
                        VALUES (%s, %s, %s)
                    """, (
                        goal_objective,
                        section2_id,
                        course_id
                    ))
                    goal_id = cursor_non_dict.lastrowid
                    message = "เพิ่มเป้าหมายสำเร็จ"
                    status_code = 201

                conn.commit()
                return jsonify({"message": message, "goal_id": goal_id}), status_code

            except mysql.connector.Error as err:
                conn.rollback()
                traceback.print_exc() # ใช้ traceback.print_exc() แทน print(f"ข้อผิดพลาดในการบันทึกข้อมูลเป้าหมาย: {err}")
                return jsonify({"error": f"ไม่สามารถบันทึกข้อมูลเป้าหมายได้: {str(err)}"}), 500
            finally:
                cursor_non_dict.close()
                conn.close()

@app.route('/course_mqa4/section3', methods=['GET', 'POST'])
def handle_section3_crud():
    try:
        conn = create_db_connection()
        if conn is None:
            return jsonify({"error": "เชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

        cursor = conn.cursor(dictionary=True)
        cursor_non_dict = conn.cursor()

        if request.method == 'GET':
            course_code = request.args.get("course_code")
            teacher_id = request.args.get("teacher_id")

            if not course_code or not teacher_id:
                return jsonify({"error": "ต้องระบุ course_code และ teacher_id"}), 400

            course_id = get_course_id(course_code, teacher_id)
            if not course_id:
                return jsonify({"error": "ไม่พบรายวิชา"}), 404

            try:
                cursor.execute("""
                    SELECT id, section_key, item_type, item_text
                    FROM section3_mqa4
                    WHERE course_id = %s
                    ORDER BY id ASC
                """, (course_id,))
                return jsonify(cursor.fetchall()), 200
            except Exception as e:
                traceback.print_exc()
                return jsonify({"error": str(e)}), 500
            finally:
                cursor.close()
                conn.close()

        elif request.method == 'POST':
            data = request.get_json()

            course_code = data.get("course_code")
            teacher_id = data.get("teacher_id")
            section_key = data.get("section_key")
            item_type = data.get("item_type")
            item_text = data.get("item_text")
            item_id = data.get("id")

            if not course_code or not teacher_id or not item_type or not item_text or not section_key:
                return jsonify({"error": "ข้อมูลไม่ครบ"}), 400

            course_id = get_course_id(course_code, teacher_id)
            if not course_id:
                return jsonify({"error": "ไม่พบรายวิชา"}), 404

            try:
                cursor_non_dict.execute("""
                    SELECT id FROM section3_mqa4
                    WHERE course_id = %s AND section_key = %s AND item_type = %s
                """, (course_id, section_key, item_type))
                existing = cursor_non_dict.fetchone()

                if existing:
                    existing_id = existing[0]
                    cursor_non_dict.execute("""
                        UPDATE section3_mqa4
                        SET item_text = %s
                        WHERE id = %s
                    """, (item_text, existing_id))
                    item_id = existing_id
                    message = "อัปเดตข้อมูลสำเร็จ"
                else:
                    cursor_non_dict.execute("""
                        INSERT INTO section3_mqa4 (course_id, section_key, item_type, item_text)
                        VALUES (%s, %s, %s, %s)
                    """, (course_id, section_key, item_type, item_text))
                    item_id = cursor_non_dict.lastrowid
                    message = "เพิ่มข้อมูลใหม่สำเร็จ"

                conn.commit()
                return jsonify({"message": message, "id": item_id}), 200

            except Exception as e:
                traceback.print_exc()
                conn.rollback()
                return jsonify({"error": str(e)}), 500
            finally:
                cursor_non_dict.close()
                conn.close()

    except Exception as outer_e:
        traceback.print_exc()
        return jsonify({"error": str(outer_e)}), 500

@app.route("/course_mqa4/section4", methods=["GET", "POST"])
def handle_section4():
    conn = create_db_connection()
    if conn is None:
        return jsonify({"error": "เชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

    cursor = conn.cursor(dictionary=True)

    if request.method == "GET":
        course_code = request.args.get("course_code")
        teacher_id = request.args.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "กรุณาระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบ course_id สำหรับวิชานี้"}), 404

        cursor.execute("SELECT * FROM section4_mqa4 WHERE course_id = %s", (course_id,))
        data = cursor.fetchone()
        return jsonify(data or {}), 200

    if request.method == "POST":
        data = request.get_json()
        action = data.get("action")
        course_code = data.get("course_code")
        teacher_id = data.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "กรุณาระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบ course_id สำหรับวิชานี้"}), 404

        if action == "delete":
            try:
                cursor.execute("DELETE FROM section4_mqa4 WHERE course_id = %s", (course_id,))
                conn.commit()
                return jsonify({"message": "ลบข้อมูลสำเร็จ"}), 200
            except Exception as e:
                conn.rollback()
                return jsonify({"error": str(e)}), 500

        # เก็บฟิลด์ต่าง ๆ
        fields = ["description", "activities", "meports", "monitoring", "duties", "duties_teacher", "assessment", "helps"]
        values = [data.get(field) for field in fields]

        try:
            cursor.execute("SELECT id FROM section4_mqa4 WHERE course_id = %s", (course_id,))
            existing = cursor.fetchone()

            if existing:
                # อัปเดต
                update_sql = f"""
                    UPDATE section4_mqa4 SET
                        {', '.join(f"{field} = %s" for field in fields)}
                    WHERE course_id = %s
                """
                cursor.execute(update_sql, (*values, course_id))
                message = "อัปเดตข้อมูลสำเร็จ"
            else:
                # เพิ่มใหม่
                insert_sql = f"""
                    INSERT INTO section4_mqa4 (course_id, {', '.join(fields)})
                    VALUES (%s, {', '.join(['%s'] * len(fields))})
                """
                cursor.execute(insert_sql, (course_id, *values))
                message = "เพิ่มข้อมูลใหม่สำเร็จ"

            conn.commit()
            return jsonify({"message": message}), 200

        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 500

    cursor.close()
    conn.close()

@app.route('/course_mqa4/section5', methods=['GET', 'POST'])
def handle_section5_mqa4():
    conn = create_db_connection()
    if conn is None:
        return jsonify({"error": "เชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor_raw = conn.cursor()

    if request.method == 'GET':
        course_code = request.args.get("course_code")
        teacher_id = request.args.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "โปรดระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบรายวิชาสำหรับ course_code และ teacher_id ที่ระบุ"}), 404

        try:
            cursor.execute("SELECT * FROM section5_mqa4 WHERE course_id = %s", (course_id,))
            result = cursor.fetchone()
            if result:
                return jsonify(result), 200
            else:
                return jsonify({"message": "ไม่พบข้อมูล section5"}), 404
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

    elif request.method == 'POST':
        data = request.get_json()
        action = data.get("action")
        item_id = data.get("id")

        course_code = data.get("course_code")
        teacher_id = data.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "ต้องระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบรายวิชาสำหรับ course_code และ teacher_id ที่ระบุ"}), 404

        if action == "delete":
            if not item_id:
                return jsonify({"error": "ต้องระบุ id สำหรับการลบ"}), 400
            try:
                cursor_raw.execute("DELETE FROM section5_mqa4 WHERE id = %s", (item_id,))
                conn.commit()
                return jsonify({"message": "ลบสำเร็จ"}), 200
            except Exception as e:
                conn.rollback()
                return jsonify({"error": str(e)}), 500
            finally:
                cursor_raw.close()
                conn.close()

        # เพิ่มหรือแก้ไข
        fields = ["training", "preparation", "prep_teacher", "location", "risk"]
        values = [data.get(field, "") for field in fields]

        try:
            # ตรวจสอบว่ามีอยู่หรือยัง
            cursor.execute("SELECT id FROM section5_mqa4 WHERE course_id = %s", (course_id,))
            existing = cursor.fetchone()

            if existing:
                # อัปเดต
                cursor_raw.execute("""
                    UPDATE section5_mqa4 SET 
                        training=%s, preparation=%s, prep_teacher=%s, location=%s, risk=%s
                    WHERE course_id = %s
                """, (*values, course_id))
                message = "อัปเดตข้อมูล section5 สำเร็จ"
            else:
                # เพิ่ม
                cursor_raw.execute("""
                    INSERT INTO section5_mqa4 (course_id, training, preparation, prep_teacher, location, risk)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (course_id, *values))
                message = "เพิ่มข้อมูล section5 สำเร็จ"

            conn.commit()
            return jsonify({"message": message}), 200

        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 500
        finally:
            cursor_raw.close()
            conn.close()

@app.route('/course_mqa4/section6', methods=['GET', 'POST'])
def handle_section6_mqa4():
    conn = create_db_connection()
    if conn is None:
        return jsonify({"error": "เชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor_raw = conn.cursor()

    if request.method == 'GET':
        course_code = request.args.get("course_code")
        teacher_id = request.args.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "โปรดระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบ course_id สำหรับวิชานี้"}), 404

        try:
            cursor.execute("SELECT * FROM section6_mqa4 WHERE course_id = %s", (course_id,))
            data = cursor.fetchone()
            return jsonify(data or {}), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

    elif request.method == 'POST':
        data = request.get_json()
        action = data.get("action")
        item_id = data.get("id")

        course_code = data.get("course_code")
        teacher_id = data.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "ต้องระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบ course_id สำหรับวิชานี้"}), 404

        # สำหรับ delete
        if action == "delete":
            if not item_id:
                return jsonify({"error": "ต้องระบุ id สำหรับการลบ"}), 400
            try:
                cursor_raw.execute("DELETE FROM section6_mqa4 WHERE id = %s", (item_id,))
                conn.commit()
                return jsonify({"message": "ลบข้อมูลสำเร็จ"}), 200
            except Exception as e:
                conn.rollback()
                return jsonify({"error": str(e)}), 500
            finally:
                cursor_raw.close()
                conn.close()

        # สำหรับ insert หรือ update
        fields = ["evaluation", "performance", "responsible", "respons_teacher", "summary"]
        values = [data.get(field, "") for field in fields]

        try:
            cursor.execute("SELECT id FROM section6_mqa4 WHERE course_id = %s", (course_id,))
            existing = cursor.fetchone()

            if existing:
                # อัปเดตข้อมูล
                cursor_raw.execute("""
                    UPDATE section6_mqa4 SET 
                        evaluation=%s, performance=%s, responsible=%s, respons_teacher=%s, summary=%s
                    WHERE course_id = %s
                """, (*values, course_id))
                message = "อัปเดตข้อมูลสำเร็จ"
            else:
                # เพิ่มข้อมูลใหม่
                cursor_raw.execute("""
                    INSERT INTO section6_mqa4 (course_id, evaluation, performance, responsible, respons_teacher, summary)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (course_id, *values))
                message = "เพิ่มข้อมูลใหม่สำเร็จ"

            conn.commit()
            return jsonify({"message": message}), 200

        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 500
        finally:
            cursor_raw.close()
            conn.close()

@app.route('/course_mqa4/section7', methods=['GET', 'POST'])
def handle_section7_mqa4():
    conn = create_db_connection()
    if conn is None:
        return jsonify({"error": "เชื่อมต่อฐานข้อมูลล้มเหลว"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor_raw = conn.cursor()

    if request.method == 'GET':
        course_code = request.args.get("course_code")
        teacher_id = request.args.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "โปรดระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบ course_id สำหรับวิชานี้"}), 404

        try:
            cursor.execute("SELECT * FROM section7_mqa4 WHERE course_id = %s", (course_id,))
            data = cursor.fetchone()
            return jsonify(data or {}), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

    elif request.method == 'POST':
        data = request.get_json()
        action = data.get("action")
        item_id = data.get("id")

        course_code = data.get("course_code")
        teacher_id = data.get("teacher_id")

        if not course_code or not teacher_id:
            return jsonify({"error": "ต้องระบุ course_code และ teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบ course_id สำหรับวิชานี้"}), 404

        # สำหรับ delete
        if action == "delete":
            if not item_id:
                return jsonify({"error": "ต้องระบุ id สำหรับการลบ"}), 400
            try:
                cursor_raw.execute("DELETE FROM section7_mqa4 WHERE id = %s", (item_id,))
                conn.commit()
                return jsonify({"message": "ลบข้อมูลสำเร็จ"}), 200
            except Exception as e:
                conn.rollback()
                return jsonify({"error": str(e)}), 500
            finally:
                cursor_raw.close()
                conn.close()

        # สำหรับ insert หรือ update
        fields = ["students", "entrepreneur", "teachers", "graduates", "planning"]
        values = [data.get(field, "") for field in fields]

        try:
            cursor.execute("SELECT id FROM section7_mqa4 WHERE course_id = %s", (course_id,))
            existing = cursor.fetchone()

            if existing:
                # อัปเดตข้อมูล
                cursor_raw.execute("""
                    UPDATE section7_mqa4 SET 
                        students=%s, entrepreneur=%s, teachers=%s, graduates=%s, planning=%s
                    WHERE course_id = %s
                """, (*values, course_id))
                message = "อัปเดตข้อมูลสำเร็จ"
            else:
                # เพิ่มข้อมูลใหม่
                cursor_raw.execute("""
                    INSERT INTO section7_mqa4 (course_id, students, entrepreneur, teachers, graduates, planning)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (course_id, *values))
                message = "เพิ่มข้อมูลใหม่สำเร็จ"

            conn.commit()
            return jsonify({"message": message}), 200

        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 500
        finally:
            cursor_raw.close()
            conn.close()
    
@app.route('/course_mqa5/section1', methods=['GET'])
def get_course_mqa5_section1():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "Missing course_code or teacher_id"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM course WHERE course_code = %s AND teacher_id = %s", (course_code, teacher_id))
    course_check = cursor.fetchone()

    if course_check:
        cursor.execute(
            "UPDATE course SET last_updated = NOW() WHERE course_code = %s AND teacher_id = %s",
            (course_code, teacher_id)
        )
        conn.commit()
    else:
        cursor.close()
        conn.close()
        return jsonify({"message": "Course not found"}), 404

    query = """
        SELECT c.course_code,
               c.course_name,
               c.credit_details,
               cur.curriculum_detail,
               b.branch_name,
               CONCAT(u.firstname, ' ', u.surname) AS teacher_name,
               c.semester,
               c.pre_requisites,
               c.co_requisites,
               c.location,
               c.last_updated
        FROM course c
        JOIN curriculum cur ON c.curriculum_id = cur.curriculum_id
        JOIN branch b ON c.branch_id = b.branch_id
        JOIN users u ON c.teacher_id = u.teacher_id
        WHERE c.course_code = %s AND c.teacher_id = %s
    """
    cursor.execute(query, (course_code, teacher_id))
    course = cursor.fetchone()
    cursor.close()
    conn.close()

    if course and course["last_updated"]:
        course["last_updated"] = convert_datetime_to_thai(course["last_updated"])
    return jsonify(course or {"message": "Course details not found"}), 200

@app.route('/course_mqa5/section1', methods=['POST'])
def update_course_mqa5_section1():
    data = request.json
    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "Missing course_code or teacher_id"}), 400

    course_name = data.get('course_name')
    credit_details = data.get('credit_details')
    location = data.get('location')
    semester = data.get('semester')
    pre_requisites = data.get('pre_requisites')
    co_requisites = data.get('co_requisites')
    curriculum_detail = data.get('curriculum_detail')

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # ตรวจสอบว่า course_code และ teacher_id นี้มีในฐานข้อมูลหรือไม่
        cursor.execute("SELECT * FROM course WHERE course_code = %s AND teacher_id = %s",
                       (course_code, teacher_id))
        course = cursor.fetchone()

        if not course:
            return jsonify({"message": "Course not found"}), 404

        # ดึง curriculum_id ของ course ที่จะอัปเดต
        curriculum_id = course.get("curriculum_id")

        # อัปเดตข้อมูลในตาราง `course`
        cursor.execute("""
            UPDATE course
            SET course_name = %s,
                credit_details = %s,
                location = %s,
                semester = %s,
                pre_requisites = %s,
                co_requisites = %s,
                last_updated = NOW()
            WHERE course_code = %s AND teacher_id = %s
        """, (course_name, credit_details, location, semester,
              pre_requisites, co_requisites, course_code, teacher_id))

        # หาก curriculum_id และ curriculum_detail ถูกระบุ ก็อัปเดตข้อมูลในตาราง `curriculum`
        if curriculum_id and curriculum_detail:
            cursor.execute("""
                UPDATE curriculum
                SET curriculum_detail = %s
                WHERE curriculum_id = %s
            """, (curriculum_detail, curriculum_id))

        # ตรวจสอบว่ามีข้อมูลในตาราง `section1_mqa5` ที่เกี่ยวข้องกับ course_id นี้หรือไม่
        course_id = course['course_id']
        cursor.execute("SELECT * FROM section1_mqa5 WHERE course_id = %s", (course_id,))
        section1_mqa5_record = cursor.fetchone()

        # ถ้าไม่มีข้อมูลใน `section1_mqa5` สำหรับ `course_id` นี้ ให้เพิ่มข้อมูลใหม่
        if not section1_mqa5_record:
            cursor.execute("""
                INSERT INTO section1_mqa5 (course_id)
                VALUES (%s)
            """, (course_id,))

        conn.commit()
        return jsonify({"message": "Course updated successfully"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"message": "Error updating course", "error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa5/section2', methods=['POST'])
def section2_post():
    data = request.get_json()
    print("ข้อมูลที่รับเข้ามาสำหรับ section2_post:", data)

    course_code = data['course_code']
    teacher_id = data['teacher_id']

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

    effectiveness_value = data.get('effectiveness')
    suggestions = data.get('suggestions_improve_teaching')

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    try:
        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        existing_section = cursor.fetchone()

        if existing_section:
            section2_id = existing_section['section2_id']
            print(f"กำลังอัปเดต Section2 ID: {section2_id}")
            cursor.execute("""
                UPDATE section2_mqa5 SET
                    effectiveness = %s,
                    suggestions_improve_teaching = %s
                WHERE section2_id = %s
            """, (
                effectiveness_value,
                suggestions,
                section2_id
            ))
        else:
            print("กำลังแทรกข้อมูล Section2 ใหม่")
            cursor.execute("""
                INSERT INTO section2_mqa5 (
                    course_id, effectiveness, suggestions_improve_teaching
                ) VALUES (%s, %s, %s)
            """, (
                course_id,
                effectiveness_value,
                suggestions
            ))
            section2_id = cursor.lastrowid
            print(f"แทรก Section2 ใหม่ด้วย Section2 ID: {section2_id}")

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Section2 สำเร็จ", "section2_id": section2_id}), 201

    except Exception as e:
        conn.rollback()
        print(f"ข้อผิดพลาดในการบันทึกข้อมูล Section2: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa5/section2', methods=['GET'])
def section2_get():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

        cursor.execute("SELECT * FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2_data = cursor.fetchone()

        if section2_data:
            # Note: effectiveness_details will be fetched via its own GET endpoint in frontend
            return jsonify(section2_data), 200
        else:
            return jsonify({"message": "ไม่พบข้อมูล Section2 สำหรับรายวิชานี้"}), 404
    except Exception as e:
        print(f"ข้อผิดพลาดในการดึงข้อมูล Section2: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- Teaching Plan Endpoints (Modified for granular UPDATE/INSERT/DELETE) ---

@app.route('/course_mqa5/teaching-plan', methods=['POST'])
def teaching_plan_post():
    data = request.get_json()
    print("กำลังประมวลผล Teaching Plan POST:", data)

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    incoming_plans = data.get('teaching_plans') # List of plans from frontend

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

    if not isinstance(incoming_plans, list):
        return jsonify({"message": "Teaching plans ต้องเป็นลิสต์"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    try:
        # Get section2_id
        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2 = cursor.fetchone()
        if not section2:
            return jsonify({"message": "ไม่พบ section2 สำหรับรายวิชานี้ โปรดบันทึก Section2 หลักก่อน"}), 404
        section2_id = section2['section2_id']

        # 1. Fetch existing plans from DB
        cursor.execute("SELECT plan_id, topic, hours, activities, media, instructor FROM teaching_plan_mqa5 WHERE section2_id = %s", (section2_id,))
        existing_plans_db = cursor.fetchall()
        existing_plan_ids = {plan['plan_id'] for plan in existing_plans_db}
        
        incoming_plan_ids = set()

        # 2. Process incoming plans (INSERT or UPDATE)
        for plan_data in incoming_plans:
            plan_id = plan_data.get('plan_id') # Get ID from frontend
            topics = plan_data.get('topics')
            hours = plan_data.get('hours')
            activities = plan_data.get('activities')
            media = plan_data.get('media')
            instructor = plan_data.get('instructor')

            # Basic validation for required fields
            if not (topics and hours and activities and media and instructor):
                missing_fields = []
                if not topics: missing_fields.append('topics')
                if not hours: missing_fields.append('hours')
                if not activities: missing_fields.append('activities')
                if not media: missing_fields.append('media')
                if not instructor: missing_fields.append('instructor')
                print(f"ข้อผิดพลาด: ฟิลด์เหล่านี้ขาดหายไป/ว่างเปล่าใน teaching plan: {missing_fields}, Data: {plan_data}")
                return jsonify({"message": f"ข้อมูลบางส่วนขาดหายไปสำหรับ teaching plan: {', '.join(missing_fields)}"}), 400

            if plan_id and plan_id in existing_plan_ids:
                # UPDATE existing plan
                incoming_plan_ids.add(plan_id) # Add to set of IDs from frontend
                cursor.execute("""
                    UPDATE teaching_plan_mqa5 SET
                        topic = %s, hours = %s, activities = %s, media = %s, instructor = %s
                    WHERE plan_id = %s AND section2_id = %s
                """, (topics, hours, activities, media, instructor, plan_id, section2_id))
                print(f"อัปเดต Teaching Plan ID: {plan_id}")
            else:
                # INSERT new plan (plan_id is None or not in existing_ids)
                cursor.execute("""
                    INSERT INTO teaching_plan_mqa5 (section2_id, topic, hours, activities, media, instructor)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (section2_id, topics, hours, activities, media, instructor))
                new_plan_id = cursor.lastrowid
                incoming_plan_ids.add(new_plan_id) # Add newly inserted ID
                print(f"แทรก Teaching Plan ใหม่ ID: {new_plan_id}")
        
        # 3. Identify and DELETE removed plans
        plans_to_delete_ids = existing_plan_ids - incoming_plan_ids
        if plans_to_delete_ids:
            # Convert set to tuple for SQL IN clause
            delete_ids_tuple = tuple(plans_to_delete_ids)
            cursor.execute(f"DELETE FROM teaching_plan_mqa5 WHERE plan_id IN ({','.join(['%s'] * len(delete_ids_tuple))}) AND section2_id = %s", (*delete_ids_tuple, section2_id))
            print(f"ลบ Teaching Plan IDs: {plans_to_delete_ids}")

        conn.commit()
        return jsonify({"message": "บันทึก Teaching Plan สำเร็จ"}), 201
    except Exception as e:
        conn.rollback()
        print(f"ข้อผิดพลาดในการบันทึก Teaching Plan: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa5/teaching-plan', methods=['GET'])
def teaching_plan_get():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2 = cursor.fetchone()
        if not section2:
            return jsonify({"message": "ไม่พบ Section2 สำหรับรายวิชานี้"}), 404

        section2_id = section2['section2_id']

        # Select plan_id as 'id' and alias 'topic' to 'topics'
        cursor.execute(
            "SELECT plan_id AS id, topic AS topics, hours, activities, media, instructor FROM teaching_plan_mqa5 WHERE section2_id = %s ORDER BY plan_id",
            (section2_id,)
        )
        teaching_plans = cursor.fetchall()

        if teaching_plans:
            return jsonify(teaching_plans), 200
        else:
            return jsonify({"message": "ไม่พบข้อมูล Teaching Plan สำหรับรายวิชานี้"}), 404
    except Exception as e:
        print(f"ข้อผิดพลาดในการดึงข้อมูล Teaching Plan: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()


# --- Deviated Topics Endpoints (Modified for granular UPDATE/INSERT/DELETE) ---

@app.route('/course_mqa5/deviated-topics', methods=['POST'])
def deviated_topics_post():
    data = request.get_json()
    print("กำลังประมวลผล Deviated Topics POST:", data)

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    incoming_deviated_topics = data.get('deviated_topics')

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

    if not isinstance(incoming_deviated_topics, list):
        return jsonify({"message": "ข้อมูล 'deviated_topics' ต้องเป็นลิสต์"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    try:
        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2 = cursor.fetchone()
        if not section2:
            return jsonify({"message": "ไม่พบ section2 สำหรับรายวิชานี้ โปรดบันทึก Section2 หลักก่อน"}), 404
        section2_id = section2['section2_id']

        # 1. Fetch existing deviated topics from DB
        cursor.execute("SELECT deviated_topic_id, topic_missed, significance, compensation_guideline FROM deviated_topics_mqa5 WHERE section2_id = %s", (section2_id,))
        existing_deviated_topics_db = cursor.fetchall()
        existing_deviated_topic_ids = {topic['deviated_topic_id'] for topic in existing_deviated_topics_db}
        
        incoming_deviated_topic_ids = set()

        # 2. Process incoming deviated topics (INSERT or UPDATE)
        for topic_data in incoming_deviated_topics:
            deviated_topic_id = topic_data.get('id') # Get ID from frontend
            topic_missed = topic_data.get('topic', '')
            significance = topic_data.get('activities', '')
            compensation_guideline = topic_data.get('instructor', '')

            # Basic validation (optional, depending on your needs)
            # if not (topic_missed and significance and compensation_guideline):
            #     print(f"ข้อผิดพลาด: ข้อมูล deviated topic ไม่ครบถ้วน: {topic_data}")
            #     return jsonify({"message": "ข้อมูล deviated topic บางส่วนขาดหายไป"}), 400

            if deviated_topic_id and deviated_topic_id in existing_deviated_topic_ids:
                # UPDATE existing deviated topic
                incoming_deviated_topic_ids.add(deviated_topic_id)
                cursor.execute("""
                    UPDATE deviated_topics_mqa5 SET
                        topic_missed = %s, significance = %s, compensation_guideline = %s
                    WHERE deviated_topic_id = %s AND section2_id = %s
                """, (topic_missed, significance, compensation_guideline, deviated_topic_id, section2_id))
                print(f"อัปเดต Deviated Topic ID: {deviated_topic_id}")
            else:
                # INSERT new deviated topic
                cursor.execute("""
                    INSERT INTO deviated_topics_mqa5 (section2_id, topic_missed, significance, compensation_guideline)
                    VALUES (%s, %s, %s, %s)
                """, (section2_id, topic_missed, significance, compensation_guideline))
                new_deviated_topic_id = cursor.lastrowid
                incoming_deviated_topic_ids.add(new_deviated_topic_id)
                print(f"แทรก Deviated Topic ใหม่ ID: {new_deviated_topic_id}")
        
        # 3. Identify and DELETE removed deviated topics
        topics_to_delete_ids = existing_deviated_topic_ids - incoming_deviated_topic_ids
        if topics_to_delete_ids:
            delete_ids_tuple = tuple(topics_to_delete_ids)
            cursor.execute(f"DELETE FROM deviated_topics_mqa5 WHERE deviated_topic_id IN ({','.join(['%s'] * len(delete_ids_tuple))}) AND section2_id = %s", (*delete_ids_tuple, section2_id))
            print(f"ลบ Deviated Topic IDs: {topics_to_delete_ids}")

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Deviated Topics สำเร็จ"}), 201

    except Exception as e:
        conn.rollback()
        print(f"ข้อผิดพลาดในการบันทึกข้อมูล Deviated Topics: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa5/deviated-topics', methods=['GET'])
def deviated_topics_get():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2 = cursor.fetchone()
        if not section2:
            return jsonify({"message": "ไม่พบ Section2 สำหรับรายวิชานี้"}), 404

        section2_id = section2['section2_id']

        # Select deviated_topic_id as 'id' and alias column names to match frontend
        cursor.execute(
            "SELECT deviated_topic_id AS id, topic_missed AS topic, significance AS activities, compensation_guideline AS instructor FROM deviated_topics_mqa5 WHERE section2_id = %s ORDER BY deviated_topic_id",
            (section2_id,)
        )
        deviated_topics = cursor.fetchall()

        if deviated_topics:
            return jsonify(deviated_topics), 200
        else:
            return jsonify({"message": "ไม่พบข้อมูล Deviated Topics สำหรับรายวิชานี้"}), 404
    except Exception as e:
        print(f"ข้อผิดพลาดในการดึงข้อมูล Deviated Topics: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

# --- Effectiveness Endpoints (Modified for granular UPDATE/INSERT/DELETE) ---

@app.route('/course_mqa5/effectiveness', methods=['POST'])
def effectiveness_post():
    data = request.get_json()
    print("กำลังประมวลผล Effectiveness POST:", data)

    course_code = data.get('course_code')
    teacher_id = data.get('teacher_id')
    incoming_effectiveness_details = data.get('effectiveness_details')

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

    if not isinstance(incoming_effectiveness_details, list):
        return jsonify({"message": "ข้อมูล 'effectiveness_details' ต้องเป็นลิสต์"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    try:
        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2 = cursor.fetchone()
        if not section2:
            return jsonify({"message": "ไม่พบ section2 สำหรับรายวิชานี้ โปรดบันทึก Section2 หลักก่อน"}), 404
        section2_id = section2['section2_id']

        # 1. Fetch existing effectiveness details from DB
        cursor.execute("SELECT effectiveness_id, outcome, method, effectiveness, obstacle FROM effectiveness_mqa5 WHERE section2_id = %s", (section2_id,))
        existing_effectiveness_db = cursor.fetchall()
        existing_effectiveness_ids = {eff['effectiveness_id'] for eff in existing_effectiveness_db}
        
        incoming_effectiveness_ids = set()

        # 2. Process incoming effectiveness details (INSERT or UPDATE)
        for row_data in incoming_effectiveness_details:
            effectiveness_id = row_data.get('id') # Get ID from frontend
            outcome = row_data.get('outcome', '')
            method = row_data.get('method', '')
            effectiveness_value = row_data.get('effectiveness')
            obstacle = row_data.get('obstacle', '')

            # Convert 'มี'/'ไม่มี' to 1/0
            if isinstance(effectiveness_value, str):
                if effectiveness_value == 'มี':
                    effectiveness_value = 1
                elif effectiveness_value == 'ไม่มี':
                    effectiveness_value = 0
                else:
                    effectiveness_value = None # Or a suitable default

            if effectiveness_id and effectiveness_id in existing_effectiveness_ids:
                # UPDATE existing effectiveness detail
                incoming_effectiveness_ids.add(effectiveness_id)
                cursor.execute("""
                    UPDATE effectiveness_mqa5 SET
                        outcome = %s, method = %s, effectiveness = %s, obstacle = %s
                    WHERE effectiveness_id = %s AND section2_id = %s
                """, (outcome, method, effectiveness_value, obstacle, effectiveness_id, section2_id))
                print(f"อัปเดต Effectiveness ID: {effectiveness_id}")
            else:
                # INSERT new effectiveness detail
                cursor.execute("""
                    INSERT INTO effectiveness_mqa5 (section2_id, outcome, method, effectiveness, obstacle)
                    VALUES (%s, %s, %s, %s, %s)
                """, (section2_id, outcome, method, effectiveness_value, obstacle))
                new_effectiveness_id = cursor.lastrowid
                incoming_effectiveness_ids.add(new_effectiveness_id)
                print(f"แทรก Effectiveness ใหม่ ID: {new_effectiveness_id}")
        
        # 3. Identify and DELETE removed effectiveness details
        effectiveness_to_delete_ids = existing_effectiveness_ids - incoming_effectiveness_ids
        if effectiveness_to_delete_ids:
            delete_ids_tuple = tuple(effectiveness_to_delete_ids)
            cursor.execute(f"DELETE FROM effectiveness_mqa5 WHERE effectiveness_id IN ({','.join(['%s'] * len(delete_ids_tuple))}) AND section2_id = %s", (*delete_ids_tuple, section2_id))
            print(f"ลบ Effectiveness IDs: {effectiveness_to_delete_ids}")

        conn.commit()
        return jsonify({"message": "บันทึกข้อมูล Effectiveness สำเร็จ"}), 201

    except Exception as e:
        conn.rollback()
        print(f"ข้อผิดพลาดในการบันทึกข้อมูล Effectiveness: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa5/effectiveness', methods=['GET'])
def effectiveness_get():
    course_code = request.args.get('course_code')
    teacher_id = request.args.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "โปรดระบุ 'course_code' และ 'teacher_id'"}), 400

    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "ไม่พบรายวิชานี้"}), 404

        cursor.execute("SELECT section2_id FROM section2_mqa5 WHERE course_id = %s", (course_id,))
        section2 = cursor.fetchone()
        if not section2:
            return jsonify({"message": "ไม่พบ Section2 สำหรับรายวิชานี้"}), 404

        section2_id = section2['section2_id']

        # Select effectiveness_id as 'id'
        cursor.execute(
            "SELECT effectiveness_id AS id, outcome, method, effectiveness, obstacle FROM effectiveness_mqa5 WHERE section2_id = %s ORDER BY effectiveness_id",
            (section2_id,)
        )
        effectiveness_data = cursor.fetchall()

        # แปลง effectiveness จาก 1 และ 0 กลับเป็น 'มี' และ 'ไม่มี' สำหรับ Frontend
        for row in effectiveness_data:
            if row['effectiveness'] == 1:
                row['effectiveness'] = 'มี'
            elif row['effectiveness'] == 0:
                row['effectiveness'] = 'ไม่มี'
            else:
                row['effectiveness'] = '' # หรือค่า default ที่เหมาะสม

        if effectiveness_data:
            return jsonify(effectiveness_data), 200
        else:
            return jsonify({"message": "ไม่พบข้อมูล Effectiveness สำหรับรายวิชานี้"}), 404
    except Exception as e:
        print(f"ข้อผิดพลาดในการดึงข้อมูล Effectiveness: {str(e)}")
        return jsonify({"message": f"เกิดข้อผิดพลาด: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

@app.route("/api/get-subject-section-names", methods=["GET"])
def get_subject_section_names():
    course_code = request.args.get("course_code")
    if not course_code:
        return jsonify({"error": "Missing course_code"}), 400

    try:
        connection = create_db_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT DISTINCT lo.section_name
            FROM subject_learning_outcomes slo
            JOIN learning_outcomes lo ON slo.learning_outcome_id = lo.id
            JOIN course c ON slo.course_id = c.course_id
            WHERE c.course_code = %s
        """
        cursor.execute(query, (course_code,))
        rows = cursor.fetchall()
        section_names = [row["section_name"] for row in rows]

        return jsonify(section_names)
    except Exception as e:
        print("❌ Error fetching section names:", e)
        return jsonify({"error": "Server error"}), 500

@app.route('/course_mqa5/section3', methods=['GET', 'POST'])
def handle_course_mqa5_section3():
    if request.method == 'GET':
        course_code = request.args.get('course_code')
        teacher_id = request.args.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                num_registered_students,
                num_students_remaining,
                num_students_withdrawn,
                num_students_final,
                education_level,
                course_name,
                instructor,
                abnormal_score_factors,
                deviation_from_plan,
                deviation_in_timing,
                deviation_in_method,
                assessment_verification_method,
                result_summary,
                reason
            FROM section3_mqa5 
            WHERE course_id = %s
        """, (course_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if result:
            return jsonify(result)
        else:
            return jsonify({"message": "No section3_mqa5 data found"}), 404

    elif request.method == 'POST':
        data = request.get_json()
        course_code = data.get('course_code')
        teacher_id = data.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT section3_id_mqa5 FROM section3_mqa5 WHERE course_id = %s", (course_id,))
        existing = cursor.fetchone()

        fields = [
            'num_registered_students',
            'num_students_remaining',
            'num_students_withdrawn',
            'num_students_final',
            'education_level',
            'course_name',
            'instructor',
            'abnormal_score_factors',
            'deviation_from_plan',
            'deviation_in_timing',
            'deviation_in_method',
            'assessment_verification_method',
            'result_summary',
            'reason'
        ]
        values = [data.get(f) for f in fields]

        try:
            if existing:
                set_clause = ", ".join([f"{f} = %s" for f in fields])
                query = f"UPDATE section3_mqa5 SET {set_clause} WHERE course_id = %s"
                print("🟡 DEBUG UPDATE QUERY:", query)
                print("🟡 DEBUG VALUES:", values + [course_id])
                cursor.execute(query, values + [course_id])
                conn.commit()
                return jsonify({
                    "message": "Section3 MQA5 updated successfully",
                    "debug": {
                        "query": query,
                        "values": values + [course_id]
                    }
                }), 200
            else:
                placeholders = ", ".join(["%s"] * (len(values) + 1))
                field_names = ", ".join(["course_id"] + fields)
                query = f"INSERT INTO section3_mqa5 ({field_names}) VALUES ({placeholders})"
                print("🟢 DEBUG INSERT QUERY:", query)
                print("🟢 DEBUG VALUES:", [course_id] + values)
                cursor.execute(query, [course_id] + values)
                conn.commit()
                return jsonify({
                    "message": "Section3 MQA5 inserted successfully",
                    "debug": {
                        "query": query,
                        "values": [course_id] + values
                    }
                }), 201
        except Exception as e:
            conn.rollback()
            print("❌ ERROR DURING DB OPERATION:", e)
            return jsonify({"message": "Database error", "error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

@app.route('/course_mqa5/section4', methods=['GET', 'POST'])
def handle_course_mqa5_section4():
    if request.method == 'GET':
        course_code = request.args.get('course_code')
        teacher_id = request.args.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                problems_teaching,
                Impact,
                organizational_issues,
                Impact_student
            FROM section4_mqa5 
            WHERE course_id = %s
        """, (course_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if result:
            return jsonify(result)
        else:
            return jsonify({"message": "No section4_mqa5 data found"}), 404

    elif request.method == 'POST':
        data = request.get_json()
        course_code = data.get('course_code')
        teacher_id = data.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT section4_id_mqa5 FROM section4_mqa5 WHERE course_id = %s", (course_id,))
        existing = cursor.fetchone()

        fields = [
            'problems_teaching',
            'Impact',
            'organizational_issues',
            'Impact_student'
        ]
        values = [data.get(f) for f in fields]

        try:
            if existing:
                set_clause = ", ".join([f"{f} = %s" for f in fields])
                query = f"UPDATE section4_mqa5 SET {set_clause} WHERE course_id = %s"
                cursor.execute(query, values + [course_id])
                conn.commit()
                return jsonify({"message": "Section4 MQA5 updated successfully"}), 200
            else:
                placeholders = ", ".join(["%s"] * (len(values) + 1))
                field_names = ", ".join(["course_id"] + fields)
                query = f"INSERT INTO section4_mqa5 ({field_names}) VALUES ({placeholders})"
                cursor.execute(query, [course_id] + values)
                conn.commit()
                return jsonify({"message": "Section4 MQA5 inserted successfully"}), 201
        except Exception as e:
            conn.rollback()
            return jsonify({"message": "Database error", "error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

@app.route('/course_mqa5/section5', methods=['GET', 'POST'])
def handle_course_mqa5_section5():
    if request.method == 'GET':
        course_code = request.args.get('course_code')
        teacher_id = request.args.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                file,
                student_evaluations,
                instructor_comments1,
                evaluation_methods,
                instructor_comments2
            FROM section5_mqa5 
            WHERE course_id = %s
        """, (course_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        return jsonify(result if result else {"message": "No section5_mqa5 data found"}), 200

    elif request.method == 'POST':
        data = request.get_json()
        course_code = data.get('course_code')
        teacher_id = data.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT section5_id_mqa5 FROM section5_mqa5 WHERE course_id = %s", (course_id,))
        existing = cursor.fetchone()

        fields = [
            'file',
            'student_evaluations',
            'instructor_comments1',
            'evaluation_methods',
            'instructor_comments2'
        ]
        values = [data.get(f) for f in fields]

        try:
            if existing:
                set_clause = ", ".join([f"{f} = %s" for f in fields])
                query = f"UPDATE section5_mqa5 SET {set_clause} WHERE course_id = %s"
                cursor.execute(query, values + [course_id])
                conn.commit()
                return jsonify({"message": "Section5 MQA5 updated successfully"}), 200
            else:
                placeholders = ", ".join(["%s"] * (len(values) + 1))
                field_names = ", ".join(["course_id"] + fields)
                query = f"INSERT INTO section5_mqa5 ({field_names}) VALUES ({placeholders})"
                cursor.execute(query, [course_id] + values)
                conn.commit()
                return jsonify({"message": "Section5 MQA5 inserted successfully"}), 201
        except Exception as e:
            conn.rollback()
            return jsonify({"message": "Database error", "error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

@app.route('/course_mqa5/section5/upload', methods=['POST'])
def upload_section5_mqa5():
    course_code = request.form.get('course_code')
    teacher_id = request.form.get('teacher_id')

    if not course_code or not teacher_id:
        return jsonify({"message": "Missing course_code or teacher_id"}), 400

    course_id = get_course_id(course_code, teacher_id)
    if not course_id:
        return jsonify({"message": "Course not found"}), 404

    uploaded_file = request.files.get('file')
    filename = None
    if uploaded_file and allowed_file(uploaded_file.filename):
        filename = secure_filename(uploaded_file.filename)

    fields = [
        'student_evaluations',
        'instructor_comments1',
        'evaluation_methods',
        'instructor_comments2'
    ]
    values = [request.form.get(f) for f in fields]

    conn = create_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT section5_id_mqa5, file FROM section5_mqa5 WHERE course_id = %s", (course_id,))
        existing = cursor.fetchone()

        old_filename = existing[1] if existing and existing[1] else None
        if filename and old_filename:
            old_path = os.path.join(app.config['UPLOAD_FOLDER'], old_filename)
            if os.path.exists(old_path):
                os.remove(old_path)

        if filename:
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            uploaded_file.save(save_path)

        if existing:
            set_clause = ", ".join([f"{f} = %s" for f in fields])
            if filename:
                set_clause = "file = %s, " + set_clause
                values = [filename] + values
            query = f"UPDATE section5_mqa5 SET {set_clause} WHERE course_id = %s"
            cursor.execute(query, values + [course_id])
        else:
            db_fields = ["course_id"] + (["file"] if filename else []) + fields
            placeholders = ", ".join(["%s"] * len(db_fields))
            query = f"INSERT INTO section5_mqa5 ({', '.join(db_fields)}) VALUES ({placeholders})"
            cursor.execute(query, [course_id] + ([filename] if filename else []) + values)

        conn.commit()
        return jsonify({"message": "Section5 MQA5 uploaded successfully"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"message": "Database error", "error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/uploads/section5/<filename>')
def download_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    
@app.route('/api/delete-learning-outcomes-by-section', methods=['DELETE'])
def delete_learning_outcomes_by_section():
    data = request.get_json()

    # Validate input
    course_code = data.get("course_code")
    section_name = data.get("section_name")

    if not course_code or not section_name:
        return jsonify({
            "success": False,
            "message": "Missing course_code or section_name"
        }), 400

    conn = create_db_connection()
    cursor = conn.cursor()

    try:
        # ตรวจสอบว่ามีข้อมูลก่อนลบ (optional)
        cursor.execute("""
            SELECT COUNT(*) FROM learning_outcomes 
            WHERE course_code = %s AND section_name = %s
        """, (course_code, section_name))
        count = cursor.fetchone()[0]

        if count == 0:
            return jsonify({
                "success": False,
                "message": "No matching learning outcomes found"
            }), 404

        # ลบจริง
        cursor.execute("""
            DELETE FROM learning_outcomes 
            WHERE course_code = %s AND section_name = %s
        """, (course_code, section_name))
        conn.commit()

        return jsonify({
            "success": True,
            "message": f"Deleted {count} learning outcome(s)"
        })
    except Exception as e:
        conn.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/course_mqa5/section6', methods=['GET', 'POST'])
def handle_course_mqa5_section6():
    if request.method == 'GET':
        course_code = request.args.get('course_code')
        teacher_id = request.args.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                improving_comments,
                other_improve,
                suggestions,
                scheduled,
                suggestions_teacher,
                Instructor_name1,
                sign1,
                Report_date1,
                Instructor_name2,
                sign2,
                Report_date2,
                Instructor_name3,
                sign3,
                Report_date3
            FROM section6_mqa5 
            WHERE course_id = %s
        """, (course_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if result:
            return jsonify(result)
        else:
            return jsonify({"message": "No section6_mqa5 data found"}), 404

    elif request.method == 'POST':
        data = request.get_json()

        course_code = data.get('course_code')
        teacher_id = data.get('teacher_id')

        if not course_code or not teacher_id:
            return jsonify({"message": "Missing course_code or teacher_id"}), 400

        course_id = get_course_id(course_code, teacher_id)
        if not course_id:
            return jsonify({"message": "Course not found"}), 404

        fields = [
            'improving_comments',
            'other_improve',
            'suggestions',
            'scheduled',
            'suggestions_teacher',
            'Instructor_name1',
            'sign1',
            'Report_date1',
            'Instructor_name2',
            'sign2',
            'Report_date2',
            'Instructor_name3',
            'sign3',
            'Report_date3'
        ]

        def parse_date(date_str):
            try:
                if not date_str:
                    return None
                try:
                    return datetime.strptime(date_str, "%Y-%m-%d").date()
                except ValueError:
                    return datetime.strptime(date_str, "%a, %d %b %Y %H:%M:%S %Z").date()
            except:
                return None

        values = []
        for f in fields:
            val = data.get(f)
            if f.startswith("Report_date") and val:
                val = parse_date(val)
            values.append(val)

        conn = create_db_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("SELECT section6_id_mqa5 FROM section6_mqa5 WHERE course_id = %s", (course_id,))
            existing = cursor.fetchone()

            if existing:
                set_clause = ", ".join([f"{f} = %s" for f in fields])
                query = f"UPDATE section6_mqa5 SET {set_clause} WHERE course_id = %s"
                cursor.execute(query, values + [course_id])
                conn.commit()
                return jsonify({"message": "Section6 MQA5 updated successfully"}), 200
            else:
                placeholders = ", ".join(["%s"] * (len(values) + 1))
                field_names = ", ".join(["course_id"] + fields)
                query = f"INSERT INTO section6_mqa5 ({field_names}) VALUES ({placeholders})"
                cursor.execute(query, [course_id] + values)
                conn.commit()
                return jsonify({"message": "Section6 MQA5 inserted successfully"}), 201

        except Exception as e:
            conn.rollback()
            return jsonify({"message": "Database error", "error": str(e)}), 500
        finally:
            cursor.close()
            conn.close()

# ✅ GET deadline: ดึงแค่ 1 แถว (id = 1)
@app.route('/deadline', methods=['GET'])
def get_deadline():
    conn = create_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT deadline_date FROM submission_deadline WHERE id = 1")
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return jsonify({"deadline": result[0] if result else "ยังไม่กำหนด"})

# ✅ POST deadline: อัปเดตแถวเดิม (id = 1)
@app.route('/deadline', methods=['POST'])
def set_deadline():
    data = request.get_json()
    new_deadline = data.get("deadline")

    if not new_deadline:
        return jsonify({"message": "Missing deadline"}), 400

    conn = create_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE submission_deadline SET deadline_date = %s WHERE id = 1",
        (new_deadline,)
    )
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"message": "อัปเดตวันกำหนดสำเร็จ"}), 200

@app.route('/api/all-teachers', methods=['GET'])
def get_all_teachers():
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT
                teacher_id,
                firstname,
                surname,
                position
            FROM users
            WHERE position IN ('อาจารย์', 'หัวหน้าสาขา')
        """
        cursor.execute(query)
        teachers_data = cursor.fetchall()

        formatted_teachers = []
        for teacher in teachers_data:
            formatted_teachers.append({
                "teacher_id": teacher["teacher_id"],
                "name": f"{teacher['firstname']} {teacher['surname']}",
                "position": teacher["position"],
                "is_head": teacher["position"] == "หัวหน้าสาขา",  # ✅ เพิ่มการระบุหัวหน้าสาขา
            })

        return jsonify(formatted_teachers), 200

    except Exception as e:
        print(f"Error fetching all teachers: {e}")
        return jsonify({"message": "Error fetching all teachers", "error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()



@app.route('/api/mqa5-status', methods=['GET'])
def get_mqa5_status():
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        course_query = """
            SELECT course_id, teacher_id, course_code, course_name
            FROM course
            WHERE teacher_id IS NOT NULL
        """
        cursor.execute(course_query)
        courses = cursor.fetchall()

        teacher_courses = {}

        for course in courses:
            teacher_id = course['teacher_id']
            course_id = course['course_id']
            course_code = course['course_code']
            course_name = course['course_name']

            if teacher_id not in teacher_courses:
                teacher_courses[teacher_id] = []

            # ✅ ตารางของ MQA5
            mqa5_sections = [f"section{i}_mqa5" for i in range(2, 7)]

            # ✅ ตารางของ MQA4 (ยกเว้น section1_mqa4)
            mqa4_tables = [
                "goal_sec2mqa4",
                "section2_mqa4",
                "section3_mqa4",
                "section4_mqa4",
                "section5_mqa4",
                "section6_mqa4",
                "section7_mqa4"
            ]

            # ✅ ตารางของ MQA3 (ยกเว้น section1)
            mqa3_tables = [
                "assessment_method_items_section4",
                "assessment_plan_items_section5",
                "course_hours",
                "course_objective_items_section2",
                "important_document_items_section6",
                "primary_textbook_items_section6",
                "section2",
                "section3",
                "section4",
                "section6",
                "section7",
                "student_achievement_review_items_section7",
                "student_evaluation_strategy_items_section7",
                "teaching_evaluation_strategy_items_section7",
                "teaching_improvement_items_section7",
                "teaching_method_items_section4",
                "teaching_plan_items_section5"
            ]

            # ✅ ตรวจความครบถ้วนของ MQA5
            mqa5_complete = True
            for table in mqa5_sections:
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE course_id = %s", (course_id,))
                if cursor.fetchone()['count'] == 0:
                    mqa5_complete = False
                    break

            # ✅ ตรวจความครบถ้วนของ MQA4
            mqa4_complete = True
            for table in mqa4_tables:
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE course_id = %s", (course_id,))
                if cursor.fetchone()['count'] == 0:
                    mqa4_complete = False
                    break

            # ✅ ตรวจความครบถ้วนของ MQA3
            mqa3_complete = True
            for table in mqa3_tables:
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE course_id = %s", (course_id,))
                if cursor.fetchone()['count'] == 0:
                    mqa3_complete = False
                    break

            # ✅ รวมเข้าในรายการของอาจารย์
            teacher_courses[teacher_id].append({
                "course_id": course_id,
                "course_code": course_code,
                "course_name": course_name,
                "mqa5": mqa5_complete,
                "mqa4": mqa4_complete,
                "mqa3": mqa3_complete
            })

        # ✅ สรุป per teacher
        result = []
        for teacher_id, course_list in teacher_courses.items():
            total_courses = len(course_list)
            completed_courses = sum(1 for c in course_list if c["mqa5"])
            is_complete = all(c["mqa5"] for c in course_list)

            result.append({
                "teacher_id": teacher_id,
                "is_complete": is_complete,
                "total_courses": total_courses,
                "completed_courses": completed_courses,
                "courses": course_list,
                "submitted_at": None  # เพิ่ม logic นี้ภายหลังได้หากต้องเก็บ timestamp
            })

        return jsonify(result), 200

    except Exception as e:
        print(f"Error in /api/mqa5-status: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"message": "Error fetching MQA5 status", "error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()



# เพิ่ม API สำหรับ debug ข้อมูลใน section tables
@app.route('/api/debug-sections/<int:course_id>', methods=['GET'])
def debug_sections(course_id):
    conn = create_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        result = {}
        
        for section_number in range(1, 7):
            section_table = f"section{section_number}_mqa5"
            
            # Get all data for this course in this section
            query = f"SELECT * FROM {section_table} WHERE course_id = %s"
            cursor.execute(query, (course_id,))
            data = cursor.fetchall()
            
            result[f"section{section_number}"] = {
                "count": len(data),
                "data": data
            }
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
    finally:
        cursor.close()
        conn.close()

@app.route('/api/my-courses', methods=['POST'])
def get_my_courses():
    import traceback
    conn = None
    cursor = None

    try:
        data = request.get_json()
        teacher_id = data.get("teacher_id")

        if not teacher_id:
            return jsonify({"message": "Missing teacher_id"}), 400

        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT 
                c.course_id,
                c.course_code,
                c.course_name
            FROM course c
            WHERE c.teacher_id = %s
            ORDER BY c.course_code
        """, (teacher_id,))
        courses = cursor.fetchall()

        # ตารางที่ใช้ตรวจสอบ มคอ.3
        mqa3_tables = [
            "assessment_method_items_section4",
            "assessment_plan_items_section5",
            "course_hours",
            "course_objective_items_section2",
            "important_document_items_section6",
            "primary_textbook_items_section6",
            "section2",
            "section3",
            "section4",
            "section6",
            "section7",
            "student_achievement_review_items_section7",
            "student_evaluation_strategy_items_section7",
            "teaching_evaluation_strategy_items_section7",
            "teaching_improvement_items_section7",
            "teaching_method_items_section4",
            "teaching_plan_items_section5"
        ]

        # ตารางที่ใช้ตรวจสอบ มคอ.4
        mqa4_tables = [
            "goal_sec2mqa4",
            "section2_mqa4",
            "section3_mqa4",
            "section4_mqa4",
            "section5_mqa4",
            "section6_mqa4",
            "section7_mqa4"
        ]

        # ตารางที่ใช้ตรวจสอบ มคอ.5
        mqa5_tables = [f"section{i}_mqa5" for i in range(2, 7)]

        result = []

        for course in courses:
            course_id = course["course_id"]

            # ✅ ตรวจสอบ มคอ.3
            mqa3_complete = True
            for table in mqa3_tables:
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE course_id = %s", (course_id,))
                if cursor.fetchone()["count"] == 0:
                    mqa3_complete = False
                    break

            # ✅ ตรวจสอบ มคอ.4
            mqa4_complete = True
            for table in mqa4_tables:
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE course_id = %s", (course_id,))
                if cursor.fetchone()["count"] == 0:
                    mqa4_complete = False
                    break

            # ✅ ตรวจสอบ มคอ.5
            mqa5_complete = True
            for table in mqa5_tables:
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE course_id = %s", (course_id,))
                if cursor.fetchone()["count"] == 0:
                    mqa5_complete = False
                    break

            result.append({
                "course_code": course["course_code"],
                "course_name": course["course_name"],
                "mqa3": mqa3_complete,
                "mqa4": mqa4_complete,
                "mqa5": mqa5_complete,
                "mqa6": False,  # ยังไม่ใช้งาน
                "submissionDate": "-",
                "late": False
            })

        return jsonify(result), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"message": "Error fetching courses", "error": str(e)}), 500

    finally:
        if cursor: cursor.close()
        if conn: conn.close()
        
@app.route('/teachers', methods=['GET'])
def get_teachers():
    import traceback
    conn = None
    cursor = None

    try:
        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT teacher_id, firstname, surname, position
            FROM users
            WHERE position != 'เจ้าหน้าที่' OR position IS NULL
            ORDER BY firstname, surname
        """
        cursor.execute(query)
        results = cursor.fetchall()

        return jsonify(results), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})

@app.get("/api/users/by-email")
def get_user_by_email():
    email = request.args.get("email")
    if not email:
        return jsonify({"error": "email is required"}), 400

    conn = None
    cursor = None
    try:
        conn = create_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT teacher_id, firstname, surname, email, position, branch_id
            FROM users
            WHERE email = %s
            LIMIT 1
        """, (email,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"found": False}), 200
        return jsonify({"found": True, "user": row}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

if __name__ == '__main__':
    print(">>> STARTING API")
    app.run(debug=True)

