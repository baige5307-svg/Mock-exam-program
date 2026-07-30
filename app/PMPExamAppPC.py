import sys
import os
import json
import random
import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QPushButton, QTextBrowser,
                             QFileDialog, QMessageBox, QGroupBox, QCheckBox,
                             QRadioButton, QButtonGroup, QProgressBar, QLineEdit)
from PyQt5.QtCore import Qt, QTimer, QSettings
from PyQt5.QtGui import QFont, QPalette, QBrush, QPixmap, QIcon


def get_resource_path(relative_path):
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


class PMPExamApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PMP 模拟考试系统 - 仅个人学习")
        self.setGeometry(100, 100, 1100, 950)

        # ==========================================
        # 【图标修改】设置自定义图标
        # ==========================================
        icon_path = get_resource_path("app.ico")
        if os.path.exists(icon_path):
            try:
                self.setWindowIcon(QIcon(icon_path))
            except Exception:
                pass
        else:
            pass

        # ==========================================
        # 【核心修改】完全独立的数据容器
        # ==========================================
        self.original_questions = []  # 原始完整题库
        self.questions_data = []  # 当前激活的题库列表

        # 1. 考试模式数据：临时存储，关闭程序或切换模式时不保存
        self.exam_answers = {}
        self.exam_score = 0

        # 2. 练习模式数据：持久化存储
        self.practice_answers = {}  # 存储格式: {index: [list_of_answers]}
        self.practice_current_index = 0  # 当前浏览到的题目索引
        self.practice_score = 0

        # 当前模式标识
        self.exam_mode = "exam"  # "exam" or "practice"

        # 当前正在显示的题库索引
        self.current_question_index = 0

        # 进度保存设置
        self.settings = QSettings("PMPExamApp", "UserProgress")

        # 计时器
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_timer_display)
        self.start_time = None
        self.elapsed_seconds = 0

        # 1. 初始化 UI
        self.init_ui()

        # 2. 加载题库
        self.load_questions_from_json()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # ==========================================
        # 设置背景图片
        # ==========================================
        self.set_background_image()

        # --- 顶部工具栏 ---
        top_layout = QHBoxLayout()

        # 模式选择
        self.mode_group = QButtonGroup()
        self.rb_exam = QRadioButton("考试模式")
        self.rb_practice = QRadioButton("练习模式")
        self.rb_exam.setChecked(True)
        self.mode_group.addButton(self.rb_exam, 0)
        self.mode_group.addButton(self.rb_practice, 1)

        # 样式
        self.rb_exam.setStyleSheet("color: white; font-weight: bold;")
        self.rb_practice.setStyleSheet("color: white; font-weight: bold;")

        # 点击事件
        self.rb_exam.clicked.connect(lambda: self.set_mode("exam"))
        self.rb_practice.clicked.connect(lambda: self.set_mode("practice"))

        top_layout.addWidget(self.rb_exam)
        top_layout.addWidget(self.rb_practice)
        top_layout.addStretch()

        # 按钮
        self.btn_load_builtin = QPushButton("加载内置题库")
        self.btn_load_builtin.clicked.connect(self.load_questions_from_json)
        self.btn_load_builtin.setStyleSheet(self.btn_style_purple())

        self.btn_start = QPushButton("开始考试")
        self.btn_start.clicked.connect(self.start_exam)
        self.btn_start.setStyleSheet(self.btn_style_blue())

        self.btn_submit = QPushButton("提交试卷")
        self.btn_submit.clicked.connect(self.submit_exam)
        self.btn_submit.setStyleSheet(self.btn_style_red())
        self.btn_submit.setEnabled(False)

        # 【新增】保存进度按钮 (仅在练习模式且正在做题时)
        self.btn_save_progress = QPushButton("保存进度")
        self.btn_save_progress.clicked.connect(self.save_current_progress)
        self.btn_save_progress.setStyleSheet(self.btn_style_gray())
        self.btn_save_progress.setVisible(False)

        # 【修改】清空进度按钮 (始终可见，方便随时重置)
        self.btn_clear_progress = QPushButton("清空进度")
        self.btn_clear_progress.clicked.connect(self.clear_practice_progress)
        self.btn_clear_progress.setStyleSheet(self.btn_style_red())  # 红色警示色
        self.btn_clear_progress.setVisible(False)  # 初始隐藏，由 set_mode 控制

        # --- 【新增】跳转题目功能 ---
        self.lbl_jump = QLabel("跳到第:")
        self.lbl_jump.setStyleSheet("color: white; font-weight: bold;")
        self.lbl_jump.setVisible(False)

        self.lineEdit_jump = QLineEdit()
        self.lineEdit_jump.setPlaceholderText("输入题号")
        self.lineEdit_jump.setMaximumWidth(80)
        self.lineEdit_jump.setVisible(False)
        self.lineEdit_jump.returnPressed.connect(self.jump_to_question)

        self.btn_jump = QPushButton("跳转")
        self.btn_jump.clicked.connect(self.jump_to_question)
        self.btn_jump.setStyleSheet(self.btn_style_blue())
        self.btn_jump.setVisible(False)

        # --- 定义 lbl_timer 和 lbl_status ---
        self.lbl_timer = QLabel("耗时: 00:00:00")
        self.lbl_timer.setFont(QFont("Arial", 10, QFont.Bold))
        self.lbl_timer.setAlignment(Qt.AlignRight)
        self.lbl_timer.setStyleSheet("color: white; font-weight: bold;")

        self.lbl_status = QLabel("状态: 就绪")
        self.lbl_status.setFont(QFont("Arial", 10))
        self.lbl_status.setStyleSheet("color: white; font-weight: bold;")

        top_layout.addWidget(self.btn_load_builtin)
        top_layout.addWidget(self.btn_start)
        top_layout.addWidget(self.btn_submit)
        top_layout.addWidget(self.btn_save_progress)
        top_layout.addWidget(self.btn_clear_progress)

        # 添加跳转控件
        top_layout.addWidget(self.lbl_jump)
        top_layout.addWidget(self.lineEdit_jump)
        top_layout.addWidget(self.btn_jump)

        # 添加状态标签
        top_layout.addWidget(self.lbl_timer, stretch=1)
        top_layout.addWidget(self.lbl_status)

        main_layout.addLayout(top_layout)

        # --- 考试区域 ---
        self.exam_widget = QWidget()
        self.exam_widget.setVisible(False)
        self.exam_widget.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 0.95);
                border-radius: 10px;
                margin: 10px;
            }
        """)

        exam_layout = QVBoxLayout(self.exam_widget)

        # 进度条 (仅在练习模式显示)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #ddd;
                border-radius: 5px;
                text-align: center;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #2196F3;
                border-radius: 5px;
            }
        """)
        exam_layout.addWidget(self.progress_bar)

        # 题目组
        self.q_group = QGroupBox("题目内容")
        q_layout = QVBoxLayout()

        self.lbl_question_type = QLabel("")
        self.lbl_question_type.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.lbl_question_type.setStyleSheet("color: #666; margin-bottom: 5px;")

        self.lbl_question_text = QTextBrowser()
        self.lbl_question_text.setFont(QFont("Microsoft YaHei", 12))
        self.lbl_question_text.setStyleSheet("background-color: transparent; border: none;")

        # 反馈与解析
        self.lbl_feedback = QLabel("")
        self.lbl_feedback.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.lbl_feedback.setAlignment(Qt.AlignCenter)
        self.lbl_feedback.setVisible(False)

        self.lbl_explanation = QLabel("")
        self.lbl_explanation.setFont(QFont("Microsoft YaHei", 10))
        self.lbl_explanation.setWordWrap(True)
        self.lbl_explanation.setVisible(False)
        self.lbl_explanation.setStyleSheet(
            "background-color: #e3f2fd; padding: 10px; border-left: 5px solid #2196F3; border-radius: 5px;")

        q_layout.addWidget(self.lbl_question_type)
        q_layout.addWidget(self.lbl_question_text)
        q_layout.addWidget(self.lbl_feedback)
        q_layout.addWidget(self.lbl_explanation)

        self.q_group.setLayout(q_layout)
        self.q_group.setStyleSheet(self.q_group_style())
        exam_layout.addWidget(self.q_group)

        # 选项组
        self.options_group = QGroupBox("选项")
        options_layout = QVBoxLayout()
        self.options_buttons = []
        for i in range(10):
            checkbox = QCheckBox()
            checkbox.setFont(QFont("Microsoft YaHei", 11))
            checkbox.setStyleSheet("color: #333;")
            checkbox.clicked.connect(self.on_option_clicked)
            self.options_buttons.append(checkbox)
            options_layout.addWidget(checkbox)
        self.options_group.setLayout(options_layout)
        self.options_group.setStyleSheet(self.q_group_style())
        exam_layout.addWidget(self.options_group)

        # 导航按钮
        nav_layout = QHBoxLayout()
        self.btn_prev = QPushButton("上一题")
        self.btn_prev.clicked.connect(self.prev_question)
        self.btn_prev.setStyleSheet(self.btn_style_gray())

        self.btn_check_answer = QPushButton("确认答案")
        self.btn_check_answer.setVisible(False)
        self.btn_check_answer.clicked.connect(self.check_and_show_answer)
        self.btn_check_answer.setStyleSheet(self.btn_style_blue())

        self.btn_next = QPushButton("下一题")
        self.btn_next.clicked.connect(self.next_question)
        self.btn_next.setStyleSheet(self.btn_style_gray())

        self.btn_submit_exam = QPushButton("提交试卷")
        self.btn_submit_exam.clicked.connect(self.submit_exam)
        self.btn_submit_exam.setVisible(False)
        self.btn_submit_exam.setStyleSheet(self.btn_style_red())

        # 【新增】退出并保存 (仅在练习模式)
        self.btn_exit_save = QPushButton("退出并保存")
        self.btn_exit_save.clicked.connect(self.exit_and_save)
        self.btn_exit_save.setVisible(False)
        self.btn_exit_save.setStyleSheet(self.btn_style_gray())

        nav_layout.addWidget(self.btn_prev)
        nav_layout.addWidget(self.btn_check_answer)
        nav_layout.addWidget(self.btn_next)
        nav_layout.addWidget(self.btn_exit_save)
        nav_layout.addWidget(self.btn_submit_exam)
        exam_layout.addLayout(nav_layout)

        main_layout.addWidget(self.exam_widget)

        # 结果区域
        self.result_widget = QWidget()
        self.result_widget.setVisible(False)
        self.result_widget.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 0.98);
                border-radius: 10px;
                margin: 10px;
            }
        """)
        result_layout = QVBoxLayout(self.result_widget)
        self.lbl_result_title = QLabel("考试结果")
        self.lbl_result_title.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        self.lbl_result_title.setStyleSheet("color: #333; margin-bottom: 20px;")

        self.lbl_score = QLabel()
        self.lbl_score.setFont(QFont("Microsoft YaHei", 14))
        self.lbl_score.setStyleSheet("color: #333; margin-bottom: 10px;")

        self.lbl_detail = QTextBrowser()
        self.lbl_detail.setStyleSheet("background-color: white; border: 1px solid #eee; border-radius: 5px;")

        result_layout.addWidget(self.lbl_result_title)
        result_layout.addWidget(self.lbl_score)
        result_layout.addWidget(self.lbl_detail)
        main_layout.addWidget(self.result_widget)

    # --- 样式辅助函数 ---
    def btn_style_purple(self):
        return """
            QPushButton { background-color: #9C27B0; color: white; padding: 5px 15px; border-radius: 5px; font-weight: bold; }
            QPushButton:hover { background-color: #7B1FA2; }
        """

    def btn_style_blue(self):
        return """
            QPushButton { background-color: #2196F3; color: white; padding: 5px 15px; border-radius: 5px; font-weight: bold; }
            QPushButton:hover { background-color: #1976D2; }
        """

    def btn_style_red(self):
        return """
            QPushButton { background-color: #f44336; color: white; padding: 5px 15px; border-radius: 5px; font-weight: bold; }
            QPushButton:hover { background-color: #d32f2f; }
        """

    def btn_style_gray(self):
        return """
            QPushButton { background-color: #E0E0E0; color: #333; padding: 5px 15px; border-radius: 5px; }
            QPushButton:hover { background-color: #BDBDBD; }
        """

    def q_group_style(self):
        return """
            QGroupBox {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """

    def set_background_image(self):
        bg_path = get_resource_path("background.jpg")
        pixmap = QPixmap(bg_path)
        if pixmap.isNull():
            self.setStyleSheet("QMainWindow { background-color: #2c3e50; }")
            return
        palette = self.palette()
        scaled_pixmap = pixmap.scaled(
            self.size(),
            Qt.KeepAspectRatioByExpanding,
            Qt.SmoothTransformation
        )
        palette.setBrush(QPalette.Window, QBrush(scaled_pixmap))
        self.setPalette(palette)
        self.setAutoFillBackground(True)

    def set_mode(self, mode):
        """切换模式时的核心逻辑：彻底隔离数据"""

        # 【新增功能】：检查当前是否正在做题
        is_examing = self.exam_widget.isVisible()

        if is_examing:
            QMessageBox.warning(self, "提示", "当前正在答题中，请先【提交试卷】或【退出并保存】后，才能切换模式。")
            return

        # 1. 停止计时器，防止后台线程干扰
        self.timer.stop()

        # 2. 隐藏所有动态界面
        self.exam_widget.setVisible(False)
        self.result_widget.setVisible(False)

        self.exam_mode = mode

        # 3. 【关键】根据模式重置状态并加载对应数据
        if mode == "exam":
            # 切换到考试模式：清空考试临时数据
            self.exam_answers = {}
            self.exam_score = 0
            self.current_question_index = 0
            self.questions_data = []  # 清空当前题库，等待 start_exam 重新加载

            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: 就绪 | 题库: {len(self.original_questions)}题")

        elif mode == "practice":
            # 切换到练习模式：从设置加载持久化数据
            self.load_practice_state_from_settings()
            # 练习模式默认加载全部题库，但此时不显示，等待用户点击“开始”
            self.questions_data = list(self.original_questions) if self.original_questions else []

            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: 就绪 | 题库: {len(self.original_questions)}题")

        # 4. 更新 UI 可见性
        self.update_ui_for_mode()

        # 【新增】解锁模式按钮，允许用户再次选择
        self.unlock_mode_buttons()

    def load_practice_state_from_settings(self):
        """从 QSettings 加载练习进度"""
        # 1. 获取原始值
        saved_index_raw = self.settings.value("practice_current_index", -1)
        answers_str = self.settings.value("practice_answers_json", "", type=str)

        # 2. 强制转换为整数
        try:
            if saved_index_raw is not None:
                self.practice_current_index = int(saved_index_raw)
            else:
                self.practice_current_index = -1
        except (ValueError, TypeError):
            self.practice_current_index = -1

        # 3. 解析答案 JSON
        if saved_index_raw != -1 and saved_index_raw < len(self.original_questions) and answers_str:
            try:
                self.practice_answers = json.loads(answers_str)

                # 【关键修复】：清洗数据，确保字典的 Key 是整数，而不是字符串
                cleaned_answers = {}
                for key, value in self.practice_answers.items():
                    try:
                        int_key = int(key)
                        cleaned_answers[int_key] = value
                    except (ValueError, TypeError):
                        print(f"警告: 跳过无法转换的索引键: {key}")

                self.practice_answers = cleaned_answers

                # 再次检查索引是否在有效范围内
                if self.practice_current_index < 0:
                    self.practice_current_index = 0

                # 计算分数
                self.practice_score = self.calculate_score(self.practice_answers)

                if hasattr(self, 'lbl_status'):
                    self.lbl_status.setText(f"状态: 已恢复上次练习进度 (第 {self.practice_current_index + 1} 题)")

            except Exception as e:
                print(f"恢复练习进度失败: {e}")
                self.reset_practice_state()
        else:
            # 如果没有保存记录，或者记录无效，则重置为从头开始
            self.reset_practice_state()

    def reset_practice_state(self):
        """重置练习状态（初始化或出错时）"""
        self.practice_answers = {}
        self.practice_current_index = 0
        self.practice_score = 0
        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(f"状态: 就绪 | 题库: {len(self.original_questions)}题")

    def update_ui_for_mode(self):
        """根据模式更新UI元素的可见性和状态"""
        is_practice = (self.exam_mode == "practice")
        # 判断当前是否正在“做题”界面（即 exam_widget 可见）
        is_examing = self.exam_widget.isVisible()

        # 1. 按钮可见性逻辑
        # 只有在“练习模式”且“正在做题”时，才显示检查、退出、保存、进度条、跳转
        if hasattr(self, 'btn_check_answer'):
            self.btn_check_answer.setVisible(is_practice and is_examing)
        if hasattr(self, 'btn_exit_save'):
            self.btn_exit_save.setVisible(is_practice and is_examing)
        if hasattr(self, 'btn_save_progress'):
            self.btn_save_progress.setVisible(is_practice and is_examing)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(is_practice and is_examing)

        # 2. 跳转功能可见性 (仅在练习模式且正在做题时)
        if hasattr(self, 'lbl_jump'):
            self.lbl_jump.setVisible(is_practice and is_examing)
            self.lineEdit_jump.setVisible(is_practice and is_examing)
            self.btn_jump.setVisible(is_practice and is_examing)

        # 3. 【修改】清空进度按钮可见性
        # 只要处于练习模式，无论是否在做题，都显示“清空进度”按钮，方便用户随时重置
        if hasattr(self, 'btn_clear_progress'):
            self.btn_clear_progress.setVisible(is_practice)

    def load_questions_from_json(self):
        json_file_path = get_resource_path("questions.json")

        try:
            if not os.path.exists(json_file_path):
                print(f"警告: 找不到题库文件 {json_file_path}")
                self.original_questions = []
                if hasattr(self, 'lbl_status'):
                    self.lbl_status.setText("状态: 未找到题库文件")
                return

            with open(json_file_path, 'r', encoding='utf-8') as f:
                self.original_questions = json.load(f)

            if not self.original_questions:
                raise ValueError("题库文件为空")

            QMessageBox.information(self, "成功",
                                    f"内置题库加载成功！\n共 {len(self.original_questions)} 道题。")

            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: 已加载内置题库 | 题目: {len(self.original_questions)}")

            # 如果当前是练习模式，加载题库后可能需要重新恢复进度
            if self.exam_mode == "practice":
                self.load_practice_state_from_settings()
                self.questions_data = list(self.original_questions)

            # 如果当前是考试模式，清空考试临时数据
            if self.exam_mode == "exam":
                self.exam_answers = {}
                self.exam_score = 0
                self.current_question_index = 0

        except json.JSONDecodeError:
            QMessageBox.critical(self, "错误", "题库文件格式错误，请检查 JSON 格式。")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载题库失败: \n{str(e)}")

    def calculate_score(self, answers_dict):
        """计算总分"""
        correct_count = 0
        if not self.original_questions:
            return 0

        for idx, ans_list in answers_dict.items():
            try:
                idx = int(idx)
            except (ValueError, TypeError):
                continue

            if idx < len(self.original_questions):
                q = self.original_questions[idx]
                correct_ans_str = str(q['answer']).strip().upper()
                correct_ans_list = sorted(list(correct_ans_str))
                if isinstance(ans_list, list):
                    if sorted(ans_list) == correct_ans_list:
                        correct_count += 1
        return correct_count

    def start_exam(self):
        if not self.original_questions:
            QMessageBox.warning(self, "警告", "请先加载题库！")
            return

        # 【新增】锁定模式按钮，防止中途切换
        self.lock_mode_buttons()

        if self.exam_mode == "practice":
            if not self.questions_data:
                self.questions_data = list(self.original_questions)

            # 确保索引在范围内
            if self.practice_current_index >= len(self.questions_data):
                self.practice_current_index = 0
            self.current_question_index = self.practice_current_index

            self.start_time = datetime.datetime.now()
            self.elapsed_seconds = 0
            self.update_timer_display()
            self.timer.start(1000)

            self.exam_widget.setVisible(True)
            self.result_widget.setVisible(False)

            if hasattr(self, 'btn_submit'):
                self.btn_submit.setEnabled(True)
            if hasattr(self, 'btn_start'):
                self.btn_start.setEnabled(False)
            if hasattr(self, 'btn_load_builtin'):
                self.btn_load_builtin.setEnabled(False)

            mode_text = "练习模式"
            total = len(self.questions_data)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: {mode_text}中... | 题目: {self.current_question_index + 1}/{total}")

            if hasattr(self, 'progress_bar'):
                self.progress_bar.setMaximum(total)
                self.progress_bar.setValue(self.current_question_index + 1)

        else:
            # 考试模式：随机抽取180题
            if len(self.original_questions) >= 180:
                self.questions_data = random.sample(self.original_questions, 180)
            else:
                self.questions_data = list(self.original_questions)
                random.shuffle(self.questions_data)

            # 考试模式重置进度
            self.current_question_index = 0
            self.exam_answers = {}
            self.exam_score = 0

            self.start_time = datetime.datetime.now()
            self.elapsed_seconds = 0
            self.update_timer_display()
            self.timer.start(1000)

            self.exam_widget.setVisible(True)
            self.result_widget.setVisible(False)

            if hasattr(self, 'btn_submit'):
                self.btn_submit.setEnabled(True)
            if hasattr(self, 'btn_start'):
                self.btn_start.setEnabled(False)
            if hasattr(self, 'btn_load_builtin'):
                self.btn_load_builtin.setEnabled(False)

            mode_text = "考试模式"
            total = len(self.questions_data)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: {mode_text}中... | 题目: {self.current_question_index + 1}/{total}")

        self.update_ui_for_mode()
        self.load_question()

    def lock_mode_buttons(self):
        """锁定模式按钮，禁止切换"""
        # 禁用另一个模式的按钮，并变灰
        if self.exam_mode == "exam":
            self.rb_practice.setEnabled(False)
            self.rb_practice.setStyleSheet("color: gray; font-weight: bold;")
            self.rb_exam.setStyleSheet("color: white; font-weight: bold;")  # 保持当前选中样式
        else:
            self.rb_exam.setEnabled(False)
            self.rb_exam.setStyleSheet("color: gray; font-weight: bold;")
            self.rb_practice.setStyleSheet("color: white; font-weight: bold;")  # 保持当前选中样式

    def unlock_mode_buttons(self):
        """解锁模式按钮，允许切换"""
        self.rb_exam.setEnabled(True)
        self.rb_practice.setEnabled(True)
        self.rb_exam.setStyleSheet("color: white; font-weight: bold;")
        self.rb_practice.setStyleSheet("color: white; font-weight: bold;")

    def jump_to_question(self):
        """跳转到指定题号"""
        if self.exam_mode != "practice":
            QMessageBox.warning(self, "提示", "仅练习模式支持跳转题目。")
            return

        try:
            text = self.lineEdit_jump.text().strip()
            if not text:
                return

            target_index = int(text) - 1  # 用户输入的是1-based，索引是0-based

            if 0 <= target_index < len(self.questions_data):
                self.save_current_answer()  # 【关键】跳转前必须保存当前题答案
                self.current_question_index = target_index
                self.practice_current_index = target_index
                self.load_question()
                self.lineEdit_jump.clear()
            else:
                QMessageBox.warning(self, "错误", f"请输入 1 到 {len(self.questions_data)} 之间的数字。")
        except ValueError:
            QMessageBox.warning(self, "错误", "请输入有效的数字。")

    def load_question(self):
        if not self.questions_data:
            return

        q = self.questions_data[self.current_question_index]
        total_questions = len(self.questions_data)
        is_last_question = (self.current_question_index == total_questions - 1)
        is_multi = len(q['answer']) > 1
        type_label = "【多选题】" if is_multi else "【单选题】"

        if hasattr(self, 'lbl_question_type'):
            self.lbl_question_type.setText(type_label)

        title = f"第 {self.current_question_index + 1} 题"
        text = f"<b>{title}</b><br><br>"
        text += f"<b>English:</b><br>{q['question_en']}<br><br>"
        text += f"<b>中文:</b><br>{q['question_cn']}"

        if hasattr(self, 'lbl_question_text'):
            self.lbl_question_text.setHtml(text)

        num_opts = len(q['options_cn'])
        if hasattr(self, 'options_buttons'):
            for i, btn in enumerate(self.options_buttons):
                if i < num_opts:
                    opt_text = q['options_cn'][i]
                    btn.setText(opt_text)
                    btn.setVisible(True)
                    btn.setChecked(False)
                    btn.setStyleSheet("")
                    btn.setEnabled(True)
                else:
                    btn.setVisible(False)

        is_practice = (self.exam_mode == "practice")

        # 【关键逻辑修改】：判断当前题目是否已确认/已解析
        is_already_verified = False
        if is_practice and self.current_question_index in self.practice_answers:
            # 如果该题在 practice_answers 中，说明之前已经答过
            user_ans = self.practice_answers[self.current_question_index]
            if user_ans:  # 如果有答案记录
                is_already_verified = True

        if is_practice:
            if hasattr(self, 'btn_check_answer'):
                # 如果已确认，隐藏确认按钮；否则显示
                self.btn_check_answer.setVisible(not is_already_verified)

            if is_already_verified:
                # 恢复已保存的答案
                user_ans_list = self.practice_answers[self.current_question_index]
                self.show_feedback(user_ans_list)

                if q.get('explanation'):
                    self.lbl_explanation.setText(f"<b>解析：</b><br>{q['explanation']}")
                    self.lbl_explanation.setVisible(True)
                else:
                    self.lbl_explanation.setVisible(False)

                # 【关键】禁用所有选项，防止修改
                if hasattr(self, 'options_buttons'):
                    for btn in self.options_buttons:
                        if btn.isVisible():
                            btn.setEnabled(False)
                            # 重新勾选之前的答案
                            current_text = btn.text().strip()
                            first_char = current_text[0].upper() if current_text and current_text[0].isalpha() else ""
                            if first_char in user_ans_list:
                                btn.setChecked(True)

            else:
                # 未确认状态：清空反馈和解析
                if hasattr(self, 'lbl_feedback') and hasattr(self, 'lbl_explanation'):
                    self.lbl_feedback.setVisible(False)
                    self.lbl_explanation.setVisible(False)
                    self.lbl_feedback.setText("")
                    self.lbl_explanation.setText("")

                # 恢复当前未保存的答案（如果有）
                current_answers_dict = self.practice_answers
                if self.current_question_index in current_answers_dict:
                    selected_answers = current_answers_dict[self.current_question_index]
                    if hasattr(self, 'options_buttons'):
                        for btn in self.options_buttons:
                            if btn.isVisible():
                                current_text = btn.text().strip()
                                first_char = current_text[0].upper() if current_text and current_text[
                                    0].isalpha() else ""
                                if first_char in selected_answers:
                                    btn.setChecked(True)

        else:
            # 考试模式：不显示解析，不验证
            if hasattr(self, 'btn_check_answer'):
                self.btn_check_answer.setVisible(False)
            if hasattr(self, 'lbl_feedback') and hasattr(self, 'lbl_explanation'):
                self.lbl_feedback.setVisible(False)
                self.lbl_explanation.setVisible(False)
                self.lbl_feedback.setText("")
                self.lbl_explanation.setText("")

            # 恢复考试模式下的答案
            current_answers_dict = self.exam_answers
            if self.current_question_index in current_answers_dict:
                selected_answers = current_answers_dict[self.current_question_index]
                if hasattr(self, 'options_buttons'):
                    for btn in self.options_buttons:
                        if btn.isVisible():
                            current_text = btn.text().strip()
                            first_char = current_text[0].upper() if current_text and current_text[
                                0].isalpha() else ""
                            if first_char in selected_answers:
                                btn.setChecked(True)

        # 导航按钮逻辑
        if hasattr(self, 'btn_prev'):
            self.btn_prev.setEnabled(self.current_question_index > 0)
        if hasattr(self, 'btn_next') and hasattr(self, 'btn_submit_exam'):
            if is_last_question:
                self.btn_next.setVisible(False)
                self.btn_submit_exam.setVisible(True)
            else:
                self.btn_next.setVisible(True)
                self.btn_submit_exam.setVisible(False)

        # 更新进度条 (练习模式)
        if hasattr(self, 'progress_bar') and is_practice:
            self.progress_bar.setValue(self.current_question_index + 1)

        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(
                f"状态: {self.exam_mode}中... | 题目: {self.current_question_index + 1}/{total_questions}")

    def on_option_clicked(self):
        # 选项点击事件，无需特殊处理，save_current_answer 会处理
        pass

    def check_and_show_answer(self):
        """确认答案并显示解析"""
        # 1. 先保存当前选择的答案
        self.save_current_answer()

        q = self.questions_data[self.current_question_index]
        user_ans_list = self.practice_answers.get(self.current_question_index, [])

        # 2. 显示反馈和解析
        self.show_feedback(user_ans_list)

        if hasattr(self, 'lbl_explanation'):
            if q.get('explanation'):
                self.lbl_explanation.setText(f"<b>解析：</b><br>{q['explanation']}")
                self.lbl_explanation.setVisible(True)
            else:
                self.lbl_explanation.setText("暂无解析")
                self.lbl_explanation.setVisible(True)

        # 3. 锁定选项
        if hasattr(self, 'options_buttons'):
            for btn in self.options_buttons:
                if btn.isVisible():
                    btn.setEnabled(False)
                    # 确保选中状态正确
                    current_text = btn.text().strip()
                    first_char = current_text[0].upper() if current_text and current_text[0].isalpha() else ""
                    if first_char in user_ans_list:
                        btn.setChecked(True)

        # 4. 隐藏确认按钮
        if hasattr(self, 'btn_check_answer'):
            self.btn_check_answer.setVisible(False)

        # 5. 自动保存进度
        self.save_current_progress(silent=True)

    def show_feedback(self, user_answers_list):
        q = self.questions_data[self.current_question_index]
        correct_ans_str = str(q['answer']).strip().upper()
        correct_ans_list = sorted(list(correct_ans_str))
        is_correct = (user_answers_list == correct_ans_list)

        if hasattr(self, 'lbl_feedback'):
            self.lbl_feedback.setVisible(True)
            if is_correct:
                self.lbl_feedback.setText("✅ 回答正确！")
                self.lbl_feedback.setStyleSheet("color: green; background-color: #e8f5e9; border-color: #c8e6c9;")
            else:
                self.lbl_feedback.setText(f"❌ 回答错误。正确答案: {correct_ans_list}")
                self.lbl_feedback.setStyleSheet("color: red; background-color: #ffebee; border-color: #ffcdd2;")

    def next_question(self):
        # 【关键修复】：在切换题目前，必须保存当前题的答案
        self.save_current_answer()

        if self.current_question_index < len(self.questions_data) - 1:
            self.current_question_index += 1
            if self.exam_mode == "practice":
                self.practice_current_index = self.current_question_index
            self.load_question()
        else:
            if self.exam_mode == "exam":
                QMessageBox.information(self, "提示", "已是最后一题，请提交试卷。")
            else:
                # 练习模式最后一题，也可以提示提交或退出
                pass

    def prev_question(self):
        # 【关键修复】：在切换题目前，必须保存当前题的答案
        self.save_current_answer()

        if self.current_question_index > 0:
            self.current_question_index -= 1
            if self.exam_mode == "practice":
                self.practice_current_index = self.current_question_index
            self.load_question()

    def save_current_answer(self):
        """保存当前题目的答案到对应的模式字典中"""
        selected_answers = []
        is_multi = len(self.questions_data[self.current_question_index]['answer']) > 1

        if hasattr(self, 'options_buttons'):
            for btn in self.options_buttons:
                if btn.isVisible() and btn.isChecked():
                    text = btn.text().strip()
                    if text:
                        first_char = text[0].upper()
                        if first_char.isalpha():
                            selected_answers.append(first_char)

        if is_multi:
            selected_answers.sort()
        else:
            if len(selected_answers) > 1:
                selected_answers = [selected_answers[0]]
            selected_answers.sort()

        # 【关键】根据当前模式，保存到不同的字典
        if self.exam_mode == "practice":
            target_dict = self.practice_answers
        else:
            target_dict = self.exam_answers

        if selected_answers:
            target_dict[self.current_question_index] = selected_answers
        else:
            # 如果用户清空了选择，是否删除该键？
            # 为了保持“已答题”的状态，即使为空也保留，或者删除。
            # 这里选择：如果之前有答案，现在清空了，则删除键，表示未作答或重置。
            if self.current_question_index in target_dict:
                del target_dict[self.current_question_index]

    def save_current_progress(self, silent=False):
        """手动保存进度 - 仅练习模式有效"""
        if self.exam_mode == "practice":
            # 确保当前题答案已保存
            self.save_current_answer()
            answers_str = json.dumps(self.practice_answers)

            self.settings.setValue("practice_current_index", self.practice_current_index)
            self.settings.setValue("practice_answers_json", answers_str)

            if not silent:
                QMessageBox.information(self, "成功", "练习进度已保存！")
        else:
            if not silent:
                QMessageBox.warning(self, "警告", "考试模式不支持保存进度。")

    def clear_practice_progress(self):
        """手动清空练习进度"""
        reply = QMessageBox.question(self, '确认',
                                     '确定要清空所有已答记录吗？\n此操作不可恢复，下次进入练习模式将从第1题重新开始。',
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            # 1. 清空内存中的数据
            self.practice_answers = {}
            self.practice_current_index = 0
            self.practice_score = 0

            # 2. 清空持久化存储 (关键：这样下次启动或切换模式时，load_practice_state_from_settings 会认为无存档)
            self.settings.remove("practice_current_index")
            self.settings.remove("practice_answers_json")

            # 3. 如果当前正在做题界面，重置显示状态
            if self.exam_widget.isVisible():
                self.current_question_index = 0
                # 重新加载第一题，此时因为字典为空，会显示为未答题状态
                self.load_question()

            # 4. 更新状态栏
            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText("状态: 进度已清空 | 题库: 0题已答")

            QMessageBox.information(self, "成功", "进度已清空。")

    def exit_and_save(self):
        """退出并保存进度"""
        if self.exam_mode == "practice":
            self.timer.stop()
            self.save_current_progress()

            self.exam_widget.setVisible(False)
            self.result_widget.setVisible(False)
            if hasattr(self, 'btn_submit'):
                self.btn_submit.setEnabled(False)
            if hasattr(self, 'btn_start'):
                self.btn_start.setEnabled(True)
            if hasattr(self, 'btn_load_builtin'):
                self.btn_load_builtin.setEnabled(True)

            # 【新增】解锁模式按钮
            self.unlock_mode_buttons()

            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: 已保存进度 | 题库: {len(self.original_questions)}题")

            QMessageBox.information(self, "提示", "已退出并保存练习进度。下次练习将继续。")
        else:
            QMessageBox.warning(self, "警告", "考试模式不能中途退出保存。")

    def update_timer_display(self):
        if self.start_time:
            current_time = datetime.datetime.now()
            delta = current_time - self.start_time
            self.elapsed_seconds = int(delta.total_seconds())
        hours = self.elapsed_seconds // 3600
        minutes = (self.elapsed_seconds % 3600) // 60
        seconds = self.elapsed_seconds % 60
        if hasattr(self, 'lbl_timer'):
            self.lbl_timer.setText(f"耗时: {hours:02d}:{minutes:02d}:{seconds:02d}")

    def submit_exam(self):
        self.timer.stop()
        self.update_timer_display()
        self.save_current_answer()

        correct_count = 0
        detail_html = "<h3 style='text-align:center; color:#333; margin-bottom:30px; border-bottom: 4px solid #2196F3; padding-bottom:10px;'>最终答题详情与解析</h3>"

        # 根据模式获取答案字典
        answers_to_check = self.practice_answers if self.exam_mode == "practice" else self.exam_answers

        for i, q in enumerate(self.questions_data):
            user_ans_list = answers_to_check.get(i, [])

            correct_ans_str = str(q['answer']).strip().upper()
            correct_ans_list = sorted(list(correct_ans_str))
            is_correct = (user_ans_list == correct_ans_list)
            if is_correct:
                correct_count += 1
                color = "green"
                status = "正确"
            else:
                color = "red"
                status = "错误"

            user_selected_texts = []
            for ans_char in user_ans_list:
                for opt in q['options_cn']:
                    if opt.strip().startswith(ans_char):
                        user_selected_texts.append(opt.strip())
                        break
            user_text_display = " | ".join(user_selected_texts) if user_selected_texts else "未作答"

            all_options_html = "<ul style='margin: 5px 0; padding-left: 20px;'>"
            for opt in q['options_cn']:
                opt_char = opt.strip()[0].upper()
                is_correct_opt = opt_char in correct_ans_list
                is_user_selected = opt_char in user_ans_list
                style = ""
                if is_correct_opt:
                    style = "color: green; font-weight: bold;"
                elif is_user_selected:
                    style = "color: red; text-decoration: line-through;"
                else:
                    style = "color: #666;"
                all_options_html += f"<li style='{style}'>{opt}</li>"
            all_options_html += "</ul>"

            q_cn_display = q['question_cn'].replace('\n', '<br>')
            q_en_display = q['question_en'].replace('\n', '<br>')

            explanation_html = ""
            if q.get('explanation'):
                explanation_html = f"""
                <div style="margin-top: 15px; padding: 12px; background-color: #e8f5e9; border-left: 5px solid #4CAF50; border-radius: 4px;">
                    <b style="color: #2E7D32;">💡 解析：</b><br>
                    <span style="color: #333;">{q['explanation'].replace(chr(10), '<br>')}</span>
                </div>
                """
            else:
                explanation_html = "<div style='margin-top:15px; color:#999; font-style:italic;'>暂无解析</div>"

            detail_html += f"""
            <div style="margin-bottom: 30px;">
                <div style="background-color: #37474F; color: white; padding: 8px 15px; border-radius: 4px 4px 0 0; font-size: 16px; font-weight:bold; display: flex; justify-content: space-between; align-items: center;">
                    <span>第 {i + 1} 题</span>
                    <span style="font-size: 14px; background-color: rgba(255,255,255,0.2); padding: 2px 8px; border-radius: 3px;">{status}</span>
                </div>
                <div style="background-color: #ffffff; border: 1px solid #e0e0e0; border-top: none; border-radius: 0 0 4px 4px; padding: 20px;">
                    <div style="margin-bottom: 15px; color: #333; line-height: 1.6;">
                        <b style="color: #1565C0;">English:</b> {q_en_display}<br>
                        <b style="color: #1565C0;">中文:</b> {q_cn_display}
                    </div>
                    <div style="background-color: #fafafa; padding: 12px; border-radius: 5px; border: 1px solid #eee;">
                        <small>
                        <div style="margin-bottom: 8px; display: flex; align-items: center;">
                            <span style="margin-right: 10px; color: #666;">你的答案:</span> 
                            <span style="color:{color}; font-weight:bold; font-size: 14px; margin-right: 10px;">{user_ans_list}</span> 
                            <span style="color: #666;">({user_text_display})</span>
                        </div>
                        <div style="margin-bottom: 8px; display: flex; align-items: center;">
                            <span style="margin-right: 10px; color: #666;">正确答案:</span> 
                            <span style="color:green; font-weight:bold; font-size: 14px;">{correct_ans_list}</span>
                        </div>
                        <hr style="border: 0; border-top: 1px solid #ddd; margin: 10px 0;">
                        <small>所有选项:</small>
                        {all_options_html}
                        </small>
                    </div>
                    {explanation_html}
                </div>
                <hr style="border: 0; border-top: 3px solid #BDBDBD; margin-top: 25px; margin-bottom: 0;">
            </div>
            """

        total = len(self.questions_data)
        percentage = (correct_count / total * 100) if total > 0 else 0

        self.exam_widget.setVisible(False)
        self.result_widget.setVisible(True)

        if hasattr(self, 'btn_submit'):
            self.btn_submit.setEnabled(False)
        if hasattr(self, 'btn_start'):
            self.btn_start.setEnabled(True)
        if hasattr(self, 'btn_load_builtin'):
            self.btn_load_builtin.setEnabled(True)
        if hasattr(self, 'rb_exam'):
            self.rb_exam.setEnabled(True)
        if hasattr(self, 'rb_practice'):
            self.rb_practice.setEnabled(True)

        # 【新增】解锁模式按钮，允许切换
        self.unlock_mode_buttons()

        if hasattr(self, 'lbl_score'):
            self.lbl_score.setText(
                f"得分: {correct_count} / {total} ({percentage:.1f}%)<br>总耗时: {self.elapsed_seconds} 秒")

        reset_html = "<br><br><button onclick='QMetaObject.invokeMethod(window, \"resetAfterExam\")' style='padding: 10px 20px; font-size: 14px; background-color: #2196F3; color: white; border: none; border-radius: 4px; cursor: pointer;'>重新考试</button>"
        if hasattr(self, 'lbl_detail'):
            self.lbl_detail.setHtml(detail_html + reset_html)

        mode_msg = "考试" if self.exam_mode == "exam" else "练习"
        QMessageBox.information(self, f"{mode_msg}结束",
                                f"{mode_msg}结束！\n正确数: {correct_count}\n总分: {percentage:.1f}%\n总耗时: {self.elapsed_seconds} 秒")

        # 【核心修改】如果是练习模式，提交试卷后，彻底清空进度
        if self.exam_mode == "practice":
            # 调用内部清空方法，清除所有答题记录和设置
            self.clear_practice_progress_internal()

            # 更新状态栏提示用户已清空
            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText("状态: 试卷已提交，进度已清空 | 题库: 0题已答")

    def resetAfterExam(self):
        self.result_widget.setVisible(False)

        if self.exam_mode == "practice":
            # 【关键修改】：练习模式下，点击“重新考试”等同于清空进度并重新开始
            # 这样下次进入练习模式时，就不会有上次的答题状态
            self.clear_practice_progress_internal()

            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText("状态: 已重置题目索引 | 题库: 0题已答")

            QMessageBox.information(self, "提示", "已清空所有答题记录，点击'开始练习'继续。")
        else:
            # 考试模式：彻底重置
            self.exam_answers = {}
            self.exam_score = 0
            self.current_question_index = 0
            self.questions_data = []
            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText("状态: 已重置")

        # 重新加载界面状态
        self.update_ui_for_mode()

    def clear_practice_progress_internal(self):
        """内部方法：清空练习进度（不弹出确认框，用于提交后重置）"""
        self.practice_answers = {}
        self.practice_current_index = 0
        self.practice_score = 0
        self.settings.remove("practice_current_index")
        self.settings.remove("practice_answers_json")
        self.current_question_index = 0
        self.load_question()


if __name__ == '__main__':
    # 【图标修改】设置应用程序图标
    # 注意：在打包时，PyInstaller 需要知道图标文件的位置
    # 如果你使用 PyInstaller 打包，请确保 app.ico 在源码目录下，并使用命令(案例)：
    # pyinstaller -F -w -i app.ico your_script_name.py

    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", 10))
    window = PMPExamApp()
    window.show()
    sys.exit(app.exec_())