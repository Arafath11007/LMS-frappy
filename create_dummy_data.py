#!/usr/bin/env python3
"""
Script to create dummy data for Frappe LMS
Creates teacher, course, student, and subscription plans
"""

import frappe
from frappe import _

def create_teacher():
    """Create a teacher profile"""
    # Check if teacher already exists
    existing = frappe.db.exists("User", {"email": "teacher@lms.com"})
    if existing:
        print(f"Teacher already exists: {existing}")
        return existing
    
    # Create teacher user
    teacher = frappe.get_doc({
        "doctype": "User",
        "email": "teacher@lms.com",
        "first_name": "John",
        "last_name": "Teacher",
        "full_name": "John Teacher",
        "user_type": "System User",
        "enabled": 1,
        "new_password": "teacher123",
        "send_welcome_email": 0
    })
    teacher.insert(ignore_permissions=True)
    
    # Add teacher role
    teacher.add_roles("LMS Teacher")
    teacher.save(ignore_permissions=True)
    
    print(f"Created teacher: {teacher.name}")
    return teacher.name

def create_student():
    """Create a student profile"""
    # Check if student already exists
    existing = frappe.db.exists("User", {"email": "student@lms.com"})
    if existing:
        print(f"Student already exists: {existing}")
        return existing
    
    # Create student user
    student = frappe.get_doc({
        "doctype": "User",
        "email": "student@lms.com",
        "first_name": "Jane",
        "last_name": "Student",
        "full_name": "Jane Student",
        "user_type": "Website User",
        "enabled": 1,
        "new_password": "student123",
        "send_welcome_email": 0
    })
    student.insert(ignore_permissions=True)
    
    # Add student role
    student.add_roles("LMS Student")
    student.save(ignore_permissions=True)
    
    print(f"Created student: {student.name}")
    return student.name

def create_course(teacher_name):
    """Create a course"""
    # Check if course already exists
    existing = frappe.db.exists("LMS Course", {"title": "Introduction to Python"})
    if existing:
        print(f"Course already exists: {existing}")
        return existing
    
    # Create course
    course = frappe.get_doc({
        "doctype": "LMS Course",
        "title": "Introduction to Python",
        "description": "Learn Python programming from scratch. This course covers variables, data types, functions, loops, and more.",
        "instructor": teacher_name,
        "status": "Published",
        "published": 1,
        "paid_course": 0,
        "enable_certification": 1
    })
    course.insert(ignore_permissions=True)
    
    print(f"Created course: {course.name}")
    return course.name

def create_subscription_plan():
    """Create subscription plans"""
    plans = [
        {
            "doctype": "LMS Subscription Plan",
            "plan_name": "Basic Plan",
            "description": "Basic subscription with access to free courses",
            "price": 0,
            "currency": "USD",
            "billing_cycle": "Monthly",
            "status": "Active"
        },
        {
            "doctype": "LMS Subscription Plan",
            "plan_name": "Premium Plan",
            "description": "Premium subscription with access to all courses",
            "price": 29.99,
            "currency": "USD",
            "billing_cycle": "Monthly",
            "status": "Active"
        },
        {
            "doctype": "LMS Subscription Plan",
            "plan_name": "Annual Plan",
            "description": "Annual subscription with all premium features",
            "price": 299.99,
            "currency": "USD",
            "billing_cycle": "Yearly",
            "status": "Active"
        }
    ]
    
    created_plans = []
    for plan_data in plans:
        existing = frappe.db.exists("LMS Subscription Plan", {"plan_name": plan_data["plan_name"]})
        if existing:
            print(f"Plan already exists: {existing}")
            created_plans.append(existing)
        else:
            plan = frappe.get_doc(plan_data)
            plan.insert(ignore_permissions=True)
            print(f"Created plan: {plan.name}")
            created_plans.append(plan.name)
    
    return created_plans

def enroll_student_in_course(student_name, course_name):
    """Enroll student in course"""
    # Check if enrollment already exists
    existing = frappe.db.exists("LMS Enrollment", {
        "student": student_name,
        "course": course_name
    })
    
    if existing:
        print(f"Enrollment already exists: {existing}")
        return existing
    
    # Create enrollment
    enrollment = frappe.get_doc({
        "doctype": "LMS Enrollment",
        "student": student_name,
        "course": course_name,
        "status": "Active",
        "enrollment_date": frappe.utils.nowdate(),
        "progress": 0
    })
    enrollment.insert(ignore_permissions=True)
    
    print(f"Created enrollment: {enrollment.name}")
    return enrollment.name

def main():
    """Main function to create all dummy data"""
    print("=" * 50)
    print("Creating Frappe LMS Dummy Data")
    print("=" * 50)
    
    try:
        # Create teacher
        print("\n1. Creating Teacher Profile...")
        teacher_name = create_teacher()
        
        # Create student
        print("\n2. Creating Student Profile...")
        student_name = create_student()
        
        # Create course
        print("\n3. Creating Course...")
        course_name = create_course(teacher_name)
        
        # Create subscription plans
        print("\n4. Creating Subscription Plans...")
        plan_names = create_subscription_plan()
        
        # Enroll student in course
        print("\n5. Enrolling Student in Course...")
        enrollment_name = enroll_student_in_course(student_name, course_name)
        
        print("\n" + "=" * 50)
        print("Dummy Data Creation Complete!")
        print("=" * 50)
        print(f"Teacher: {teacher_name}")
        print(f"Student: {student_name}")
        print(f"Course: {course_name}")
        print(f"Plans: {', '.join(plan_names)}")
        print(f"Enrollment: {enrollment_name}")
        print("=" * 50)
        
    except Exception as e:
        print(f"Error creating dummy data: {e}")
        frappe.log_error(f"Error creating LMS dummy data: {e}")
        raise

if __name__ == "__main__":
    main()