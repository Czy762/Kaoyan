"""考研练习题库（规则驱动，内置经典题，可复算判分）。

题目按科目组织，含答案与解析；主观题不启用（当前仅客观单选）。
用于「练习出题」功能与论文中的确定性描述。
"""
from __future__ import annotations

import random
from typing import Any

BANK: dict[str, list[dict[str, Any]]] = {
    "数学": [
        {
            "question_id": "math-001", "subject": "数学", "question_type": "单选题",
            "stem": "极限 lim(x→0) sinx/x 的值是？",
            "options": {"A": "0", "B": "1", "C": "∞", "D": "不存在"},
            "answer": "B", "analysis": "重要极限：lim(x→0) sinx/x = 1。",
            "knowledge_points": ["极限", "重要极限"], "difficulty": 1,
        },
        {
            "question_id": "math-002", "subject": "数学", "question_type": "单选题",
            "stem": "设 f(x)=x²，则 f′(2) = ？",
            "options": {"A": "2", "B": "4", "C": "8", "D": "0"},
            "answer": "B", "analysis": "f′(x)=2x，f′(2)=4。",
            "knowledge_points": ["导数", "求导法则"], "difficulty": 1,
        },
        {
            "question_id": "math-003", "subject": "数学", "question_type": "单选题",
            "stem": "不定积分 ∫x dx = ？",
            "options": {"A": "x²/2 + C", "B": "x² + C", "C": "1 + C", "D": "x³/3 + C"},
            "answer": "A", "analysis": "幂函数积分公式：∫x dx = x²/2 + C。",
            "knowledge_points": ["不定积分", "基本积分公式"], "difficulty": 1,
        },
        {
            "question_id": "math-004", "subject": "数学", "question_type": "单选题",
            "stem": "矩阵 A = [[1,0],[0,1]]（二阶单位阵）的秩是？",
            "options": {"A": "0", "B": "1", "C": "2", "D": "4"},
            "answer": "C", "analysis": "单位阵满秩，秩等于阶数 2。",
            "knowledge_points": ["线性代数", "矩阵的秩"], "difficulty": 2,
        },
        {
            "question_id": "math-005", "subject": "数学", "question_type": "单选题",
            "stem": "事件 A、B 独立，P(A)=0.5，P(B)=0.4，则 P(A∩B)= ？",
            "options": {"A": "0.9", "B": "0.2", "C": "0.1", "D": "0.45"},
            "answer": "B", "analysis": "独立事件：P(A∩B)=P(A)·P(B)=0.5×0.4=0.2。",
            "knowledge_points": ["概率论", "独立事件"], "difficulty": 2,
        },
        {
            "question_id": "math-006", "subject": "数学", "question_type": "单选题",
            "stem": "定积分 ∫₀¹ x dx 的值是？",
            "options": {"A": "1/2", "B": "1", "C": "0", "D": "2"},
            "answer": "A", "analysis": "∫₀¹ x dx = x²/2|₀¹ = 1/2。",
            "knowledge_points": ["定积分", "牛顿-莱布尼茨公式"], "difficulty": 1,
        },
        {
            "question_id": "math-007", "subject": "数学", "question_type": "单选题",
            "stem": "行列式 det([[1,2],[3,4]]) 的值是？",
            "options": {"A": "-2", "B": "2", "C": "10", "D": "-10"},
            "answer": "A", "analysis": "二阶行列式 = 1×4 − 2×3 = −2。",
            "knowledge_points": ["线性代数", "行列式"], "difficulty": 1,
        },
        {
            "question_id": "math-008", "subject": "数学", "question_type": "单选题",
            "stem": "极限 lim(x→∞) (1 + 1/x)^x 的值是？",
            "options": {"A": "1", "B": "e", "C": "∞", "D": "0"},
            "answer": "B", "analysis": "第二个重要极限：lim(x→∞)(1+1/x)^x = e。",
            "knowledge_points": ["极限", "重要极限"], "difficulty": 1,
        },
        {
            "question_id": "math-009", "subject": "数学", "question_type": "单选题",
            "stem": "由方程 x² + y² = 1 确定的隐函数在点 (0, 1) 处的导数 y′ 是？",
            "options": {"A": "0", "B": "1", "C": "-1", "D": "不存在"},
            "answer": "A", "analysis": "两边对 x 求导：2x + 2yy′=0，代入 (0,1) 得 y′=0。",
            "knowledge_points": ["导数", "隐函数求导"], "difficulty": 2,
        },
        {
            "question_id": "math-010", "subject": "数学", "question_type": "单选题",
            "stem": "已知 P(A)=0.4，P(B)=0.3，P(A∪B)=0.5，则 P(A∩B) 是？",
            "options": {"A": "0.2", "B": "0.1", "C": "0.12", "D": "0.7"},
            "answer": "A", "analysis": "P(A∪B)=P(A)+P(B)−P(A∩B)，故 P(A∩B)=0.4+0.3−0.5=0.2。",
            "knowledge_points": ["概率论", "加法公式"], "difficulty": 2,
        },
        {
            "question_id": "math-011", "subject": "数学", "question_type": "单选题",
            "stem": "等比级数 Σ(n=1→∞) (1/2)^n 的和是？",
            "options": {"A": "2", "B": "1", "C": "1/2", "D": "发散"},
            "answer": "B", "analysis": "公比 |q|=1/2<1，和 = (1/2)/(1−1/2) = 1。",
            "knowledge_points": ["级数", "等比级数"], "difficulty": 2,
        },
        {
            "question_id": "math-012", "subject": "数学", "question_type": "单选题",
            "stem": "微分方程 y′ = y 的通解是？",
            "options": {"A": "y = C·e^x", "B": "y = C·e^(−x)", "C": "y = Cx", "D": "y = x + C"},
            "answer": "A", "analysis": "分离变量：dy/y = dx，积分得 ln|y| = x + C₁，即 y = C·e^x。",
            "knowledge_points": ["常微分方程", "可分离变量方程"], "difficulty": 2,
        },
    ],
    "英语": [
        {
            "question_id": "eng-001", "subject": "英语", "question_type": "单选题",
            "stem": "The old man was forced to ______ the project due to lack of funds.（老人因资金不足被迫放弃这个项目）",
            "options": {"A": "abandon", "B": "absorb", "C": "abrupt", "D": "absent"},
            "answer": "A", "analysis": "abandon 放弃；absorb 吸收；abrupt 突然的；absent 缺席的。",
            "knowledge_points": ["词汇", "动词辨析"], "difficulty": 2,
        },
        {
            "question_id": "eng-002", "subject": "英语", "question_type": "单选题",
            "stem": "Neither the students nor the teacher ______ the answer.（主谓一致）",
            "options": {"A": "know", "B": "knows", "C": "are knowing", "D": "have known"},
            "answer": "B", "analysis": "neither...nor... 就近原则：谓语与最近的主语 the teacher 一致，用单数 knows。",
            "knowledge_points": ["语法", "主谓一致"], "difficulty": 2,
        },
        {
            "question_id": "eng-003", "subject": "英语", "question_type": "单选题",
            "stem": "Reading: The new policy aims to reduce carbon emissions by 2030. The word \"aims\" here most probably means ______.",
            "options": {"A": "misses", "B": "intends", "C": "fails", "D": "delays"},
            "answer": "B", "analysis": "aim to do 旨在/打算做某事，与 intend 同义。",
            "knowledge_points": ["阅读理解", "词义推断"], "difficulty": 2,
        },
        {
            "question_id": "eng-004", "subject": "英语", "question_type": "单选题",
            "stem": "She quickly ______ the new method after a week of practice.（一周练习后她很快掌握了新方法）",
            "options": {"A": "adapted", "B": "adopted", "C": "adept", "D": "adjusted"},
            "answer": "B", "analysis": "adopt 采用/采纳；adapt 适应（to）；adept 熟练的（形容词）；adjust 调整。",
            "knowledge_points": ["词汇", "形近词辨析"], "difficulty": 3,
        },
        {
            "question_id": "eng-005", "subject": "英语", "question_type": "单选题",
            "stem": "By the time he arrived, the meeting ______ for ten minutes.",
            "options": {"A": "has begun", "B": "had been on", "C": "has been on", "D": "began"},
            "answer": "B", "analysis": "by the time + 过去时，主句用过去完成时；begin 是短暂动词，持续十分钟用 be on。",
            "knowledge_points": ["语法", "时态"], "difficulty": 3,
        },
        {
            "question_id": "eng-006", "subject": "英语", "question_type": "单选题",
            "stem": "The findings are ______ for the development of the field.（这些发现对该领域的发展意义重大）",
            "options": {"A": "significant", "B": "silent", "C": "slight", "D": "sensitive"},
            "answer": "A", "analysis": "significant 重要的/意义重大的；silent 沉默的；slight 轻微的；sensitive 敏感的。",
            "knowledge_points": ["词汇", "形容词辨析"], "difficulty": 2,
        },
        {
            "question_id": "eng-007", "subject": "英语", "question_type": "单选题",
            "stem": "This is the house ______ Lu Xun once lived in.",
            "options": {"A": "where", "B": "which", "C": "what", "D": "who"},
            "answer": "B", "analysis": "定语从句中 live in 缺宾语（in which 或 which/that 均可），where 是关系副词，不能作宾语。",
            "knowledge_points": ["语法", "定语从句"], "difficulty": 2,
        },
        {
            "question_id": "eng-008", "subject": "英语", "question_type": "单选题",
            "stem": "If I ______ about the meeting, I would have attended it.",
            "options": {"A": "know", "B": "knew", "C": "had known", "D": "have known"},
            "answer": "C", "analysis": "与过去事实相反的虚拟语气：If + had done，主句 would have done。",
            "knowledge_points": ["语法", "虚拟语气"], "difficulty": 2,
        },
        {
            "question_id": "eng-009", "subject": "英语", "question_type": "单选题",
            "stem": "Experts are trying to ______ the damage caused by the earthquake.（专家们正试图评估地震造成的损失）",
            "options": {"A": "estimate", "B": "establish", "C": "exhibit", "D": "expand"},
            "answer": "A", "analysis": "estimate 评估/估计；establish 建立；exhibit 展示；expand 扩张。",
            "knowledge_points": ["词汇", "动词辨析"], "difficulty": 2,
        },
        {
            "question_id": "eng-010", "subject": "英语", "question_type": "单选题",
            "stem": "Reading: The passage suggests that online learning ______ traditional classrooms in some aspects.（文中暗示网络学习在某些方面……传统课堂）",
            "options": {"A": "may replace", "B": "has replaced", "C": "must replace", "D": "never challenges"},
            "answer": "A", "analysis": "suggest 表“暗示”时按事实陈述；may 表可能推测，符合“某些方面”的限定语气。",
            "knowledge_points": ["阅读理解", "推理判断"], "difficulty": 3,
        },
        {
            "question_id": "eng-011", "subject": "英语", "question_type": "单选题",
            "stem": "The bridge ______ last year has been open to traffic.",
            "options": {"A": "building", "B": "built", "C": "to build", "D": "having built"},
            "answer": "B", "analysis": "过去分词短语 built last year 作后置定语，表被动与完成。",
            "knowledge_points": ["语法", "非谓语动词"], "difficulty": 2,
        },
        {
            "question_id": "eng-012", "subject": "英语", "question_type": "单选题",
            "stem": "As a ______ of his hard work, he was admitted to a top university.（作为他努力的结果，他被顶尖大学录取）",
            "options": {"A": "consequence", "B": "conference", "C": "confidence", "D": "connection"},
            "answer": "A", "analysis": "as a consequence of 作为……的结果；conference 会议；confidence 信心；connection 联系。",
            "knowledge_points": ["词汇", "固定搭配"], "difficulty": 2,
        },
    ],
    "政治": [
        {
            "question_id": "pol-001", "subject": "政治", "question_type": "单选题",
            "stem": "物质的唯一特性是（ ）。",
            "options": {"A": "运动", "B": "客观实在性", "C": "可知性", "D": "时空性"},
            "answer": "B", "analysis": "物质的唯一特性是客观实在性；运动是物质的根本属性。",
            "knowledge_points": ["马克思主义基本原理", "物质观"], "difficulty": 1,
        },
        {
            "question_id": "pol-002", "subject": "政治", "question_type": "单选题",
            "stem": "中国共产党第一次全国代表大会召开的时间是（ ）。",
            "options": {"A": "1921 年", "B": "1927 年", "C": "1935 年", "D": "1945 年"},
            "answer": "A", "analysis": "中共一大 1921 年 7 月在上海召开，标志中国共产党诞生。",
            "knowledge_points": ["中国近现代史纲要", "党史"], "difficulty": 1,
        },
        {
            "question_id": "pol-003", "subject": "政治", "question_type": "单选题",
            "stem": "中国共产党的根本宗旨是（ ）。",
            "options": {"A": "解放思想", "B": "全心全意为人民服务", "C": "实事求是", "D": "自力更生"},
            "answer": "B", "analysis": "党的根本宗旨是全心全意为人民服务。",
            "knowledge_points": ["毛中特", "党的建设"], "difficulty": 1,
        },
        {
            "question_id": "pol-004", "subject": "政治", "question_type": "单选题",
            "stem": "检验真理的唯一标准是（ ）。",
            "options": {"A": "权威观点", "B": "逻辑推理", "C": "实践", "D": "多数人意见"},
            "answer": "C", "analysis": "实践是检验真理的唯一标准，这是马克思主义认识论的基本观点。",
            "knowledge_points": ["马克思主义基本原理", "认识论"], "difficulty": 1,
        },
        {
            "question_id": "pol-005", "subject": "政治", "question_type": "单选题",
            "stem": "党的历史上生死攸关的转折点、确立毛泽东领导地位的会议是（ ）。",
            "options": {"A": "八七会议", "B": "遵义会议", "C": "瓦窑堡会议", "D": "中共七大"},
            "answer": "B", "analysis": "1935 年遵义会议是党的历史上一个生死攸关的转折点。",
            "knowledge_points": ["中国近现代史纲要", "党史"], "difficulty": 2,
        },
        {
            "question_id": "pol-006", "subject": "政治", "question_type": "单选题",
            "stem": "唯物辩证法的总特征是（ ）。",
            "options": {"A": "联系与发展", "B": "对立与统一", "C": "量变与质变", "D": "否定与肯定"},
            "answer": "A", "analysis": "唯物辩证法的总特征（两个基本观点）是联系的观点和发展的观点。",
            "knowledge_points": ["马克思主义基本原理", "唯物辩证法"], "difficulty": 1,
        },
        {
            "question_id": "pol-007", "subject": "政治", "question_type": "单选题",
            "stem": "矛盾的基本属性是（ ）。",
            "options": {"A": "普遍性与特殊性", "B": "同一性与斗争性", "C": "主要与次要", "D": "内因与外因"},
            "answer": "B", "analysis": "矛盾的基本属性是同一性和斗争性；普遍性与特殊性、主次矛盾是矛盾问题的范畴。",
            "knowledge_points": ["马克思主义基本原理", "对立统一规律"], "difficulty": 2,
        },
        {
            "question_id": "pol-008", "subject": "政治", "question_type": "单选题",
            "stem": "认识过程中第一次能动的飞跃是（ ）。",
            "options": {"A": "从理性认识回到实践", "B": "从感性认识上升到理性认识", "C": "从实践到认识", "D": "从认识到实践"},
            "answer": "B", "analysis": "认识过程的第一次飞跃：感性认识上升到理性认识；第二次飞跃：理性认识回到实践。",
            "knowledge_points": ["马克思主义基本原理", "认识论"], "difficulty": 2,
        },
        {
            "question_id": "pol-009", "subject": "政治", "question_type": "单选题",
            "stem": "社会存在与社会意识的关系中，起决定作用的是（ ）。",
            "options": {"A": "社会意识", "B": "社会存在", "C": "意识形态", "D": "上层建筑"},
            "answer": "B", "analysis": "社会存在决定社会意识，社会意识具有相对独立性并反作用于社会存在。",
            "knowledge_points": ["马克思主义基本原理", "历史唯物主义"], "difficulty": 1,
        },
        {
            "question_id": "pol-010", "subject": "政治", "question_type": "单选题",
            "stem": "中国近代史上第一个不平等条约是（ ）。",
            "options": {"A": "《南京条约》", "B": "《马关条约》", "C": "《辛丑条约》", "D": "《北京条约》"},
            "answer": "A", "analysis": "1842 年《南京条约》是近代中国第一个不平等条约，中国开始沦为半殖民地半封建社会。",
            "knowledge_points": ["中国近现代史纲要", "近代史"], "difficulty": 1,
        },
        {
            "question_id": "pol-011", "subject": "政治", "question_type": "单选题",
            "stem": "作出把党和国家工作中心转移到经济建设上来、实行改革开放历史性决策的会议是（ ）。",
            "options": {"A": "中共八大", "B": "十一届三中全会", "C": "中共十二大", "D": "中共十三大"},
            "answer": "B", "analysis": "1978 年十一届三中全会作出改革开放的伟大决策，实现伟大历史转折。",
            "knowledge_points": ["中国近现代史纲要", "改革开放"], "difficulty": 2,
        },
        {
            "question_id": "pol-012", "subject": "政治", "question_type": "单选题",
            "stem": "党的三大优良作风不包括（ ）。",
            "options": {"A": "理论联系实际", "B": "密切联系群众", "C": "批评与自我批评", "D": "实事求是"},
            "answer": "D", "analysis": "三大优良作风：理论联系实际、密切联系群众、批评与自我批评；实事求是是党的思想路线。",
            "knowledge_points": ["毛中特", "党的建设"], "difficulty": 2,
        },
    ],
    "专业课": [
        {
            "question_id": "ds-001", "subject": "专业课", "question_type": "单选题",
            "stem": "栈（Stack）的特点是（ ）。",
            "options": {"A": "先进先出", "B": "后进先出", "C": "随机存取", "D": "两端均可插入"},
            "answer": "B", "analysis": "栈是后进先出（LIFO）的线性结构；队列才是先进先出。",
            "knowledge_points": ["数据结构", "栈"], "difficulty": 1,
        },
        {
            "question_id": "ds-002", "subject": "专业课", "question_type": "单选题",
            "stem": "具有 n 个结点的满二叉树的高度（层数，根为第 1 层）为（ ）。",
            "options": {"A": "n/2", "B": "log₂n", "C": "log₂(n+1)", "D": "n-1"},
            "answer": "C", "analysis": "满二叉树结点数 n=2^h-1，故 h=log₂(n+1)。",
            "knowledge_points": ["数据结构", "二叉树"], "difficulty": 2,
        },
        {
            "question_id": "ds-003", "subject": "专业课", "question_type": "单选题",
            "stem": "快速排序的平均时间复杂度为（ ）。",
            "options": {"A": "O(n)", "B": "O(n log n)", "C": "O(n²)", "D": "O(log n)"},
            "answer": "B", "analysis": "快排平均 O(n log n)，最坏（基本有序）退化为 O(n²)。",
            "knowledge_points": ["数据结构", "排序"], "difficulty": 2,
        },
        {
            "question_id": "ds-004", "subject": "专业课", "question_type": "单选题",
            "stem": "图的深度优先遍历（DFS）通常借助（ ）实现。",
            "options": {"A": "队列", "B": "栈或递归", "C": "堆", "D": "散列表"},
            "answer": "B", "analysis": "DFS 借助栈（或递归）；BFS 借助队列。",
            "knowledge_points": ["数据结构", "图"], "difficulty": 2,
        },
        {
            "question_id": "ds-005", "subject": "专业课", "question_type": "单选题",
            "stem": "哈希表解决冲突的常用方法中，（ ）将同义词存到同一链表中。",
            "options": {"A": "线性探测", "B": "链地址法", "C": "二次探测", "D": "再哈希法"},
            "answer": "B", "analysis": "链地址法把冲突元素放入同一链表；探测法在表内找空位。",
            "knowledge_points": ["数据结构", "哈希表"], "difficulty": 2,
        },
        {
            "question_id": "ds-006", "subject": "专业课", "question_type": "单选题",
            "stem": "对二叉排序树进行（ ）遍历可得到递增序列。",
            "options": {"A": "先序", "B": "中序", "C": "后序", "D": "层序"},
            "answer": "B", "analysis": "二叉排序树中序遍历得到递增有序序列。",
            "knowledge_points": ["数据结构", "二叉排序树"], "difficulty": 1,
        },
        {
            "question_id": "ds-007", "subject": "专业课", "question_type": "单选题",
            "stem": "堆排序的空间复杂度为（ ）。",
            "options": {"A": "O(1)", "B": "O(n)", "C": "O(log n)", "D": "O(n log n)"},
            "answer": "A", "analysis": "堆排序原地进行，额外空间 O(1)；归并排序空间 O(n)。",
            "knowledge_points": ["数据结构", "排序"], "difficulty": 2,
        },
        {
            "question_id": "ds-008", "subject": "专业课", "question_type": "单选题",
            "stem": "Dijkstra 算法求单源最短路径的前提是（ ）。",
            "options": {"A": "边权非负", "B": "图连通且无环", "C": "边权全相等", "D": "图必须为树"},
            "answer": "A", "analysis": "Dijkstra 要求边权非负；有负权边时可能得出错误结果，应用 Bellman-Ford。",
            "knowledge_points": ["数据结构", "最短路径"], "difficulty": 2,
        },
        {
            "question_id": "ds-009", "subject": "专业课", "question_type": "单选题",
            "stem": "折半查找的适用条件是（ ）。",
            "options": {"A": "无序的顺序表", "B": "有序的顺序表", "C": "无序链表", "D": "有序链表"},
            "answer": "B", "analysis": "折半查找要求顺序存储且按关键字有序；链表无法随机访问，不适合折半查找。",
            "knowledge_points": ["数据结构", "查找"], "difficulty": 1,
        },
        {
            "question_id": "ds-010", "subject": "专业课", "question_type": "单选题",
            "stem": "邻接矩阵更适合存储（ ）。",
            "options": {"A": "稠密图", "B": "稀疏图", "C": "带权图", "D": "无向图"},
            "answer": "A", "analysis": "邻接矩阵空间 O(n²)，适合稠密图；稀疏图用邻接表更省空间。",
            "knowledge_points": ["数据结构", "图的存储"], "difficulty": 2,
        },
        {
            "question_id": "ds-011", "subject": "专业课", "question_type": "单选题",
            "stem": "广度优先遍历（BFS）通常借助（ ）实现。",
            "options": {"A": "栈", "B": "队列", "C": "堆", "D": "递归"},
            "answer": "B", "analysis": "BFS 借助队列逐层访问；DFS 借助栈或递归。",
            "knowledge_points": ["数据结构", "图的遍历"], "difficulty": 1,
        },
        {
            "question_id": "ds-012", "subject": "专业课", "question_type": "单选题",
            "stem": "下列排序算法中，稳定的是（ ）。",
            "options": {"A": "快速排序", "B": "堆排序", "C": "归并排序", "D": "简单选择"},
            "answer": "C", "analysis": "归并排序稳定；快排、堆排、简单选择排序都不稳定。",
            "knowledge_points": ["数据结构", "排序"], "difficulty": 2,
        },
    ],
}

SUBJECTS = tuple(BANK.keys())


def draw_questions(subject: str, count: int = 5, seed: int | None = None) -> list[dict[str, Any]]:
    """从题库抽题（默认返回不带答案的副本；判分在服务端进行）。"""
    pool = BANK.get(subject, [])
    if not pool:
        return []
    rng = random.Random(seed)
    picked = rng.sample(pool, min(count, len(pool)))
    result = []
    for question in picked:
        result.append({
            "question_id": question["question_id"],
            "subject": question["subject"],
            "question_type": question["question_type"],
            "stem": question["stem"],
            "options": question["options"],
            "knowledge_points": question["knowledge_points"],
            "difficulty": question["difficulty"],
        })
    return result


def grade_answer(question_id: str, answer: str) -> dict[str, Any] | None:
    """判分单题：答对返回 correct=True 与解析；题目不存在返回 None。"""
    for pool in BANK.values():
        for question in pool:
            if question["question_id"] == question_id:
                correct = str(answer or "").strip().upper() == str(question["answer"]).strip().upper()
                return {
                    "question_id": question_id,
                    "correct": correct,
                    "correct_answer": question["answer"],
                    "analysis": question["analysis"],
                    "knowledge_points": question["knowledge_points"],
                    "stem": question["stem"],
                }
    return None
