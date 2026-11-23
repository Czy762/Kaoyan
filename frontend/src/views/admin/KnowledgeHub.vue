<!-- Admin Knowledge Hub - CRUD management page -->
<template>
  <div class="knowledge-hub">
    <div class="page-header">
      <h2>📚 考研知识库管理</h2>
      <div class="header-actions">
        <el-button type="primary" @click="openUploadDialog">
          <el-icon><Upload /></el-icon> 上传文件
        </el-button>
        <el-button plain @click="openBatchUploadDialog">
          <el-icon><Folder /></el-icon> 批量上传
        </el-button>
        <el-button @click="refreshData">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stats-row">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ stats.total }}</div>
          <div class="stat-label">总文档数</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value success">{{ stats.enabled }}</div>
          <div class="stat-label">已启用</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value warning">{{ stats.disabled }}</div>
          <div class="stat-label">已禁用</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ Object.keys(stats.categories).length }}</div>
          <div class="stat-label">分类数</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 搜索和过滤 -->
    <el-card shadow="never" class="filter-card">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="搜索文档..." clearable class="filter-input" @change="loadDocuments" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="filters.category" placeholder="全部分类" clearable class="filter-select" @change="onCategoryFilterChange">
            <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </el-select>
        </el-form-item>
        <el-form-item label="子分类">
          <el-select v-model="filters.sub_category" placeholder="全部子分类" clearable class="filter-select" @change="loadDocuments" :disabled="!filters.category">
            <el-option v-for="sub in subOptionsFor(filters.category)" :key="sub" :label="sub" :value="sub" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.enabled" placeholder="全部状态" clearable class="filter-select" @change="loadDocuments">
            <el-option label="已启用" :value="true" />
            <el-option label="已禁用" :value="false" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 文档列表 -->
    <el-card shadow="never">
      <div v-if="selectedRows.length" class="batch-toolbar" style="display: flex; align-items: center; gap: 12px; padding: 10px 14px; background: var(--color-surface-muted); border-radius: 4px; margin-bottom: 12px; flex-wrap: wrap;">
        <span style="font-size: var(--text-sm); color: var(--ink-2);">已选 {{ selectedRows.length }} 项</span>
        <el-button size="small" type="success" @click="batchToggleSelected(true)">批量启用</el-button>
        <el-button size="small" type="warning" @click="batchToggleSelected(false)">批量禁用</el-button>
        <el-button size="small" type="primary" @click="openBatchCategoryDialog">批量改分类</el-button>
        <el-button size="small" type="danger" @click="batchDeleteSelected">批量删除</el-button>
        <el-button size="small" @click="selectedRows = []">取消选择</el-button>
      </div>
      <el-table :data="documents" v-loading="loading" stripe @selection-change="onSelectionChange">
        <el-table-column type="selection" width="48" />
        <el-table-column label="资料名称" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">{{ displayName(row) }}</template>
        </el-table-column>
        <el-table-column label="文件类型" width="88" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="fileTypeTag(row.source_file)">{{ fileTypeLabel(row.source_file) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="130">
          <template #default="{ row }">
            <el-tag size="small" :type="categoryType(row.category)">{{ row.category }}</el-tag>
            <el-tag v-if="row.sub_category" size="small" type="info" style="margin-left: 4px;">{{ row.sub_category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="page" label="页码" width="64" align="center" />
        <el-table-column prop="content" label="内容预览" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="content-preview">{{ row.content?.slice(0, 60) }}...</span>
          </template>
        </el-table-column>
        <el-table-column prop="enabled" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.enabled ? 'success' : 'danger'" size="small">
              {{ row.enabled ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="更新时间" width="152">
          <template #default="{ row }">
            <span class="cell-time">{{ formatTime(row.updated_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="214" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="previewDocument(row)">预览</el-button>
            <el-button link type="primary" @click="editDocument(row)">编辑</el-button>
            <el-button link :type="row.enabled ? 'warning' : 'success'" @click="toggleDocument(row)">
              {{ row.enabled ? '禁用' : '启用' }}
            </el-button>
            <el-button link type="danger" @click="deleteDocument(row)">删除</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <el-empty v-if="!loading" description="暂无文档" />
        </template>
      </el-table>

      <!-- 分页 -->
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :total="pagination.total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="loadDocuments"
        @current-change="loadDocuments"
        class="pagination"
      />
    </el-card>

    <!-- 单文件上传对话框 -->
    <el-dialog v-model="uploadVisible" title="上传文件到知识库" width="500px" destroy-on-close>
      <el-alert type="info" :closable="false" style="margin-bottom: 16px">
        支持 PDF、Word、txt、md 格式文件，系统会自动提取文本内容并构建向量索引
      </el-alert>
      <el-form label-width="80px">
        <el-form-item label="选择文件">
          <el-upload
            ref="singleUploadRef"
            action=""
            :auto-upload="false"
            :disabled="uploading"
            :show-file-list="false"
            :on-change="handleSingleFileChange"
            :limit="1"
            accept=".pdf,.docx,.doc,.txt,.md"
          >
            <el-button type="primary">选择文件</el-button>
            <template #tip>
              <div class="el-upload__tip">支持 PDF、Word、txt、md 格式（单个文件最大 100MB）</div>
            </template>
          </el-upload>
          <div v-if="uploadForm.file" class="selected-file">
            <el-icon><Document /></el-icon>
            <span>{{ uploadForm.file.name }}</span>
          </div>
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="uploadForm.category" placeholder="请选择分类" style="width: 100%">
            <el-option v-for="cat in categoryOptions" :key="cat.value" :label="cat.label" :value="cat.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="子分类">
          <el-select v-model="uploadForm.sub_category" allow-create filterable clearable placeholder="选填，如：词汇 / 真题 / 高数" style="width: 100%">
            <el-option v-for="sub in subOptionsFor(uploadForm.category)" :key="sub" :label="sub" :value="sub" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="uploading" label="处理进度">
          <div style="width: 100%">
            <el-progress
              v-if="singlePhase === 'uploading'"
              :percentage="singleProgress"
              :stroke-width="12"
            />
            <el-progress
              v-else
              :percentage="100"
              :indeterminate="true"
              :stroke-width="12"
            />
            <div class="phase-line">
              <span v-if="singlePhase === 'uploading'">正在上传文件…</span>
              <span v-else class="vectorizing-text">
                <el-icon class="is-loading"><Loading /></el-icon>
                文件已上传，正在解析文本并构建向量索引（文件越大越耗时）…
              </span>
              <span v-if="singlePhase === 'uploading'">{{ singleProgress }}%</span>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button v-if="uploading" type="danger" plain :disabled="cancelling" @click="cancelSingleUpload">
          <el-icon v-if="cancelling" class="is-loading"><Loading /></el-icon>
          {{ cancelling ? '正在取消…' : '取消上传' }}
        </el-button>
        <el-button @click="uploadVisible = false" :disabled="uploading">关闭</el-button>
        <el-button type="primary" :loading="uploading" :disabled="uploading" @click="uploadSingleFile">确认上传</el-button>
      </template>
    </el-dialog>

    <!-- 批量上传对话框 -->
    <el-dialog v-model="batchUploadVisible" title="批量上传文件" width="680px" destroy-on-close>
      <el-alert type="info" :closable="false" style="margin-bottom: 16px">
        上传完成后系统会逐份解析文本并构建向量索引，文件越大越耗时，期间请勿关闭页面；可随时「停止上传」跳过剩余文件（已开始处理的文件会继续完成）。
      </el-alert>
      <el-form label-width="80px">
        <el-form-item label="选择文件">
          <el-upload
            ref="batchUploadRef"
            action=""
            :auto-upload="false"
            multiple
            :disabled="uploading"
            :show-file-list="false"
            :on-change="handleFileSelect"
            :on-remove="handleFileRemove"
            drag
            accept=".pdf,.docx,.doc,.txt,.md"
          >
            <el-icon class="el-icon--upload"><Upload /></el-icon>
            <div class="el-upload__text">将文件拖到此处，或<em>点击选择</em></div>
            <template #tip>
              <div class="el-upload__tip">支持 PDF、Word、txt、md 格式，可同时选择多个文件（单个文件最大 100MB）</div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="uploadForm.category" style="width: 100%">
            <el-option v-for="cat in categoryOptions" :key="cat.value" :label="cat.label" :value="cat.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="子分类">
          <el-select v-model="uploadForm.sub_category" allow-create filterable clearable placeholder="选填，如：词汇 / 真题 / 高数" style="width: 100%">
            <el-option v-for="sub in subOptionsFor(uploadForm.category)" :key="sub" :label="sub" :value="sub" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="batchFiles.length" label="上传进度">
          <div style="width: 100%">
            <el-progress
              :percentage="batchProgress"
              :stroke-width="14"
              :status="batchStatus"
            />
            <div style="display: flex; justify-content: space-between; font-size: var(--text-xs); color: var(--ink-4); margin-top: 6px;">
              <span>已完成 {{ batchSuccessCount + batchFailedCount + batchCancelledCount + batchDuplicateCount }}/{{ batchFiles.length }}</span>
              <span v-if="batchUploading">正在上传，可随时停止</span>
              <span v-else-if="stoppingBatch">正在停止…</span>
              <span v-else-if="hasBatchFailed">失败 {{ batchFailedCount }} 个，可重试</span>
              <span v-else-if="batchCancelledCount">已停止：取消 {{ batchCancelledCount }} 个</span>
              <span v-else-if="batchDuplicateCount && batchProgress === 100">完成：{{ batchDuplicateCount }} 个已存在跳过</span>
              <span v-else-if="batchProgress === 100">全部完成</span>
            </div>
          </div>
        </el-form-item>
        <el-form-item v-if="batchFiles.length" label="文件列表">
          <div style="width: 100%; max-height: 300px; overflow-y: auto; border: 1px solid #ebeef5; border-radius: 4px;">
            <div
              v-for="(f, idx) in visibleBatchFiles"
              :key="idx"
              style="display: flex; align-items: flex-start; gap: 8px; padding: 8px 12px; border-bottom: 1px solid #f2f3f5;"
            >
              <el-icon v-if="f.status === 'uploading'" class="is-loading" style="color: var(--blue); font-size: 16px; margin-top: 2px;"><Loading /></el-icon>
              <el-icon v-else-if="f.status === 'vectorizing'" class="is-loading" style="color: var(--color-sage); font-size: 16px; margin-top: 2px;"><Loading /></el-icon>
              <el-icon v-else-if="f.status === 'success'" style="color: var(--green); font-size: 16px; margin-top: 2px;"><CircleCheckFilled /></el-icon>
              <el-icon v-else-if="f.status === 'failed'" style="color: var(--red); font-size: 16px; margin-top: 2px;"><CircleCloseFilled /></el-icon>
              <el-icon v-else-if="f.status === 'cancelled'" style="color: var(--ink-4); font-size: 16px; margin-top: 2px;"><RemoveFilled /></el-icon>
              <el-icon v-else-if="f.status === 'duplicate'" style="color: var(--gold); font-size: 16px; margin-top: 2px;"><WarningFilled /></el-icon>
              <el-icon v-else style="color: var(--ink-4); font-size: 16px; margin-top: 2px;"><Document /></el-icon>
              <div style="flex: 1; min-width: 0;">
                <div style="display: flex; justify-content: space-between; gap: 8px; font-size: 13px; line-height: 20px;">
                  <span style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" :title="f.name">{{ f.name }}</span>
                  <span v-if="f.status === 'uploading'" style="color: var(--blue); white-space: nowrap;">上传中 {{ f.progress }}%</span>
                  <span v-else-if="f.status === 'vectorizing'" style="color: var(--color-sage); white-space: nowrap;">解析向量化中…</span>
                  <span v-else-if="f.status === 'failed'" style="color: var(--red); white-space: nowrap;">失败</span>
                  <span v-else-if="f.status === 'success'" style="color: var(--green); white-space: nowrap;">成功</span>
                  <span v-else-if="f.status === 'cancelled'" style="color: var(--ink-4); white-space: nowrap;">已取消</span>
                  <span v-else-if="f.status === 'duplicate'" style="color: var(--gold); white-space: nowrap;">已存在</span>
                  <span v-else style="color: var(--ink-4); white-space: nowrap;">等待中</span>
                </div>
                <div v-if="f.status === 'uploading'" style="height: 4px; background: #e4e7ed; border-radius: 2px; margin-top: 6px; overflow: hidden;">
                  <div :style="{ width: (f.progress || 0) + '%', height: '100%', background: 'var(--blue)', borderRadius: '2px', transition: 'width 0.3s ease' }"></div>
                </div>
                <div v-else-if="f.status === 'vectorizing'" style="height: 4px; background: #e4e7ed; border-radius: 2px; margin-top: 6px; overflow: hidden;">
                  <div style="width: 40%; height: 100%; background: linear-gradient(90deg, #e8c47c, var(--color-sage)); border-radius: 2px; animation: indeterminate-slide 1.2s ease-in-out infinite;"></div>
                </div>
                <div v-else-if="f.status === 'failed'" style="font-size: var(--text-xs); color: var(--red); margin-top: 2px; word-break: break-all;">{{ f.error }}</div>
              </div>
            </div>
            <!-- 超出预览条数时：显示剩余数量，点击展开/收起 -->
            <div v-if="batchFiles.length > BATCH_PREVIEW_LIMIT" class="batch-more-toggle" @click="showAllBatchFiles = !showAllBatchFiles">
              <el-icon style="margin-right: 4px;">
                <ArrowDown v-if="!showAllBatchFiles" />
                <ArrowUp v-else />
              </el-icon>
              {{ showAllBatchFiles ? '收起列表' : `展开全部（共 ${batchFiles.length} 个文件）` }}
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button v-if="hasBatchFailed && !batchUploading" type="warning" @click="retryFailedBatch">重试失败</el-button>
        <el-button @click="batchUploadVisible = false" :disabled="batchUploading">关闭</el-button>
        <el-button v-if="batchUploading" type="danger" :disabled="stoppingBatch" @click="stopBatchUpload">
          <el-icon v-if="stoppingBatch" class="is-loading"><Loading /></el-icon>
          {{ stoppingBatch ? '正在停止…' : '停止上传' }}
        </el-button>
        <el-button v-else type="primary" :loading="uploading" :disabled="!batchFiles.length" @click="uploadBatchFiles">批量上传</el-button>
      </template>
    </el-dialog>

    <!-- 批量改分类对话框 -->
    <el-dialog v-model="batchCategoryVisible" title="批量修改分类" width="420px" destroy-on-close>
      <el-form :model="batchCatForm" label-width="80px">
        <el-form-item label="目标分类">
          <el-select v-model="batchCatForm.category" placeholder="选择一级分类" style="width: 100%" @change="onBatchCatCategoryChange">
            <el-option v-for="cat in categoryOptions" :key="cat.value" :label="cat.label" :value="cat.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="子分类">
          <el-select v-model="batchCatForm.sub_category" allow-create filterable clearable placeholder="选填，如：词汇 / 真题 / 高数" style="width: 100%">
            <el-option v-for="sub in subOptionsFor(batchCatForm.category)" :key="sub" :label="sub" :value="sub" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchCategoryVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitBatchCategory">确定</el-button>
      </template>
    </el-dialog>

    <!-- 编辑对话框（只读） -->
    <el-dialog v-model="dialogVisible" title="编辑文档信息" width="500px" destroy-on-close>
      <el-form :model="form" label-width="100px">
        <el-form-item label="资料名称">
          <el-input v-model="form.guide_name" placeholder="如：2024年数学一真题解析" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="form.category" placeholder="选择分类" style="width: 100%">
            <el-option v-for="cat in categoryOptions" :key="cat.value" :label="cat.label" :value="cat.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="子分类">
          <el-select v-model="form.sub_category" allow-create filterable clearable placeholder="选填，如：词汇 / 真题 / 高数" style="width: 100%">
            <el-option v-for="sub in subOptionsFor(form.category)" :key="sub" :label="sub" :value="sub" />
          </el-select>
        </el-form-item>
        <el-form-item label="启用状态">
          <el-switch v-model="form.enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 预览对话框（通用：PDF iframe / 文本 / Word下载） -->
    <el-dialog v-model="previewVisible" :title="`文档预览 - ${previewDoc ? displayName(previewDoc) : ''}`" width="80%" top="6vh" destroy-on-close>
      <div v-loading="previewLoading" class="preview-content">
        <div class="preview-header">
          <h3>{{ previewDoc ? displayName(previewDoc) : '' }}</h3>
          <el-tag>{{ previewDoc?.category }}</el-tag>
          <el-tag v-if="previewDoc?.source_file" type="info">{{ previewDoc?.source_file }}</el-tag>
        </div>
        <el-alert v-if="previewError" type="error" :title="previewError" :closable="false" show-icon />
        <template v-else-if="previewInfo">
          <!-- PDF: iframe -->
          <div v-if="previewInfo.preview_strategy === 'iframe'" class="pdf-preview-container">
            <iframe :src="previewInfo.file_url" class="pdf-iframe" title="文件预览" frameborder="0"></iframe>
          </div>
          <!-- TXT/MD: 文本渲染 -->
          <div v-else-if="previewInfo.preview_strategy === 'text'" class="preview-body">
            <pre>{{ previewDoc?.preview_content || previewDoc?.content }}</pre>
          </div>
          <!-- Word/Excel: 下载提示 -->
          <div v-else class="preview-download">
            <el-icon :size="32"><Document /></el-icon>
            <p>该文件类型不支持在线预览</p>
            <el-button type="primary" tag="a" :href="downloadUrl" download>下载原文件</el-button>
          </div>
        </template>
        <div class="preview-footer">
          <span v-if="previewDoc?.full_content_length">全文长度：{{ previewDoc.full_content_length }} 字</span>
          <el-button
            v-if="previewDoc?.source_file"
            type="primary"
            size="small"
            @click="downloadPDF"
          >下载原文件</el-button>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, reactive, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Document, Upload, Folder, Loading, CircleCheckFilled, CircleCloseFilled, RemoveFilled, ArrowDown, ArrowUp, WarningFilled } from '@element-plus/icons-vue'
import { knowledgeApi } from '@/api/knowledge'

const loading = ref(false)
const documents = ref([])
const stats = ref({ total: 0, enabled: 0, disabled: 0, categories: {} })
const categories = ref([])
const dialogVisible = ref(false)
const previewVisible = ref(false)
const uploadVisible = ref(false)
const batchUploadVisible = ref(false)
const editingDoc = ref(null)
const submitting = ref(false)
const uploading = ref(false)
const formRef = ref(null)
const previewDoc = ref(null)
const pdfPreviewUrl = ref('')
const previewInfo = ref(null)
const previewError = ref('')
const previewLoading = ref(false)

const fileTypeLabel = (sourceFile) => {
  if (!sourceFile) return '文本'
  const ext = sourceFile.toLowerCase().match(/\.(\w+)$/)
  return ext ? ext[1].toUpperCase() : '文件'
}
// 展示名称：优先指南名；旧数据 guide_name 是 uuid 重命名后的 8 位 hex 编号，回退原文件名
const displayName = (doc) => {
  if (!doc) return '未命名文档'
  const name = doc.guide_name || ''
  const fileStem = (doc.source_file || '').replace(/\.[^.]+$/, '')
  if (/^[0-9a-f]{8}$/i.test(name)) return fileStem || '未命名文档'
  return name || fileStem || '未命名文档'
}
// 更新时间：兼容 ISO 带毫秒（2026-11-02T09:27:56.914000）与普通字符串
const formatTime = (v) => {
  if (!v) return '—'
  const str = String(v).replace('T', ' ')
  return str.includes('.') ? str.slice(0, 16) : str.slice(0, 16)
}
const fileTypeTag = (sourceFile) => {
  if (!sourceFile) return 'info'
  const ext = sourceFile.toLowerCase().match(/\.(\w+)$/)?.[1]
  return { pdf: 'danger', docx: 'warning', doc: 'warning', md: 'success', txt: 'info' }[ext] || 'info'
}
const uploadForm = reactive({ category: 'general', sub_category: '', file: null })

// ---------- 单文件上传（支持阶段反馈 + 取消） ----------
// 服务端为同步「上传 + 解析 + 向量化」，大文件耗时可达数分钟
const singlePhase = ref('uploading') // uploading（字节上传） | vectorizing（服务端解析+向量化）
const singleProgress = ref(0)
const cancelling = ref(false)
let singleAbortController = null

const uploadSingleFile = async () => {
  if (!uploadForm.file) {
    ElMessage.warning('请选择文件')
    return
  }
  uploading.value = true
  cancelling.value = false
  singlePhase.value = 'uploading'
  singleProgress.value = 0
  singleAbortController = new AbortController()
  try {
    const formData = new FormData()
    formData.append('file', uploadForm.file)
    formData.append('category', uploadForm.category)
    if (uploadForm.sub_category) formData.append('sub_category', uploadForm.sub_category)

    const res = await knowledgeApi.uploadSingle(formData, (evt) => {
      if (evt.total) {
        singleProgress.value = Math.round((evt.loaded / evt.total) * 100)
        // 字节上传完毕，进入服务端解析 + 向量化阶段
        if (singleProgress.value >= 100) singlePhase.value = 'vectorizing'
      }
    }, singleAbortController.signal)
    if (res?.document?.status === 'duplicate') {
      ElMessage.warning('该文件内容已存在于知识库，已跳过重复上传')
    } else {
      ElMessage.success(res.message || '上传成功')
    }
    uploadVisible.value = false
    refreshData()
  } catch (e) {
    if (e.name === 'CanceledError' || e.code === 'ERR_CANCELED') {
      ElMessage.warning('已取消上传。若文件已开始解析向量化，服务端可能仍在后台处理，可稍后刷新列表确认')
    } else if (e.code === 'ECONNABORTED' || e.message?.includes('timeout')) {
      ElMessage.error('上传超时（超过 10 分钟）。文件过大或向量化耗时过长，可拆分文件后重试')
    } else {
      const detail = e.response?.data?.detail
      ElMessage.error(typeof detail === 'string' ? detail : '上传失败')
    }
  } finally {
    uploading.value = false
    cancelling.value = false
    singleAbortController = null
  }
}

const cancelSingleUpload = () => {
  if (!singleAbortController) return
  cancelling.value = true
  singleAbortController.abort()
}

// ---------- 批量上传（支持终止：已开始的不打断，未开始的取消） ----------
// batchFiles 每项 { raw, name, size, status, error, progress }
// status: pending 排队中 / uploading 上传中 / vectorizing 解析向量化中 / success 成功 / failed 失败 / cancelled 已取消
const batchFiles = ref([])
const cancelRequested = ref(false)
const stoppingBatch = ref(false)
// 文件列表默认只展示前 5 条，超出部分通过「展开全部」查看
const BATCH_PREVIEW_LIMIT = 5
const showAllBatchFiles = ref(false)
const visibleBatchFiles = computed(() =>
  showAllBatchFiles.value ? batchFiles.value : batchFiles.value.slice(0, BATCH_PREVIEW_LIMIT)
)

const batchProgress = computed(() => {
  if (!batchFiles.value.length) return 0
  const done = batchFiles.value.filter(f => ['success', 'failed', 'cancelled', 'duplicate'].includes(f.status)).length
  return Math.round((done / batchFiles.value.length) * 100)
})
const batchStatus = computed(() => {
  if (batchProgress.value !== 100) return undefined
  if (batchFailedCount.value > 0 || batchCancelledCount.value > 0 || batchDuplicateCount.value > 0) return 'warning'
  return 'success'
})
const batchSuccessCount = computed(() => batchFiles.value.filter(f => f.status === 'success').length)
const batchFailedCount = computed(() => batchFiles.value.filter(f => f.status === 'failed').length)
const batchCancelledCount = computed(() => batchFiles.value.filter(f => f.status === 'cancelled').length)
const batchDuplicateCount = computed(() => batchFiles.value.filter(f => f.status === 'duplicate').length)
const hasBatchFailed = computed(() => batchFailedCount.value > 0)
const batchUploading = computed(() => batchFiles.value.some(f => f.status === 'uploading' || f.status === 'vectorizing'))
const singleUploadRef = ref(null)
const batchUploadRef = ref(null)

const filters = reactive({ keyword: '', category: '', sub_category: '', enabled: null })
const pagination = reactive({ page: 1, pageSize: 20, total: 0 })

// 批量操作
const selectedRows = ref([])
const subCategories = ref({})
const batchCategoryVisible = ref(false)
const batchCatForm = reactive({ category: '', sub_category: '' })
// 根据一级分类返回可用的二级分类候选
const subOptionsFor = (cat) => (subCategories.value[cat] || []).filter(Boolean)

const onCategoryFilterChange = () => {
  filters.sub_category = ''
  loadDocuments()
}
const onBatchCatCategoryChange = () => {
  batchCatForm.sub_category = ''
}
const onSelectionChange = (rows) => {
  selectedRows.value = rows
}

const form = reactive({
  guide_name: '',
  category: 'general',
  sub_category: '',
  content: '',
  page: 0,
  tags: [],
  source_file: '',
  enabled: true
})

const categoryOptions = [
  { label: '政治', value: '政治' },
  { label: '英语', value: '英语' },
  { label: '数学', value: '数学' },
  { label: '专业课', value: '专业课' },
  { label: '通用', value: 'general' }
]

const tagOptions = ['真题', '考点', '讲义', '笔记', '解析']

const categoryType = (cat) => {
  const types = {
    '政治': 'warning',
    '英语': 'primary',
    '数学': 'danger',
    '专业课': 'success',
    'general': 'info'
  }
  return types[cat] || 'info'
}

const loadDocuments = async () => {
  loading.value = true
  try {
    const res = await knowledgeApi.list({
      page: pagination.page,
      page_size: pagination.pageSize,
      category: filters.category || undefined,
      sub_category: filters.sub_category || undefined,
      keyword: filters.keyword || undefined,
      enabled: filters.enabled
    })
    documents.value = res.items || []
    pagination.total = res.total || 0
  } catch (e) {
    ElMessage.error('加载文档列表失败')
  } finally {
    loading.value = false
  }
}

const loadStats = async () => {
  try {
    stats.value = await knowledgeApi.getStatistics()
    const cats = await knowledgeApi.getCategories()
    categories.value = cats.categories || []
    subCategories.value = cats.sub_categories || {}
  } catch (e) {
    console.error('加载统计失败', e)
  }
}

// 移除手动添加功能，只保留文件上传

const editDocument = (row) => {
  editingDoc.value = row
  Object.assign(form, { ...row })
  dialogVisible.value = true
}

const openUploadDialog = () => {
  uploadVisible.value = true
  Object.assign(uploadForm, { category: 'general', sub_category: '', file: null })
}

const openBatchUploadDialog = () => {
  batchUploadVisible.value = true
  batchFiles.value = []
  cancelRequested.value = false
  stoppingBatch.value = false
  showAllBatchFiles.value = false
  uploadForm.sub_category = ''
}

const handleSingleFileChange = (file) => {
  uploadForm.file = file.raw
}

const toBatchItem = (f) => ({
  raw: f.raw,
  name: f.name,
  size: f.size,
  status: 'pending',
  error: '',
  progress: 0,
})

const handleFileSelect = (file, fileList) => {
  batchFiles.value = fileList.map(toBatchItem)
}

const handleFileRemove = (file, fileList) => {
  batchFiles.value = fileList.map(toBatchItem)
}

const uploadBatchFiles = async () => {
  if (batchFiles.value.length === 0) {
    ElMessage.warning('请选择文件')
    return
  }
  const files = batchFiles.value
  // 只重置「失败 / 排队中」的文件，已成功 / 已取消的保持原状态，避免重试时整批重传
  files.forEach(f => { if (f.status === 'failed' || f.status === 'pending') { f.status = 'pending'; f.error = ''; f.progress = 0 } })
  cancelRequested.value = false
  stoppingBatch.value = false
  uploading.value = true
  // 并发 3 逐个上传：每个文件独立进度与结果，避免大批量单请求超时/无反馈
  const CONCURRENCY = 3
  let next = 0
  const worker = async () => {
    while (true) {
      // 终止检查：已开始的不打断，未开始的直接退出
      if (cancelRequested.value) return
      if (next >= files.length) return
      const f = files[next++]
      if (f.status === 'success' || f.status === 'cancelled') continue
      f.status = 'uploading'
      f.progress = 0
      try {
        const formData = new FormData()
        formData.append('file', f.raw)
        formData.append('category', uploadForm.category)
        if (uploadForm.sub_category) formData.append('sub_category', uploadForm.sub_category)
        const res = await knowledgeApi.uploadSingle(formData, (evt) => {
          if (evt.total) {
            f.progress = Math.round((evt.loaded / evt.total) * 100)
            // 字节上传完毕，进入服务端解析 + 向量化阶段
            if (f.progress >= 100 && f.status === 'uploading') f.status = 'vectorizing'
          }
        })
        if (res?.document?.status === 'duplicate') {
          f.status = 'duplicate'
          f.error = ''
        } else {
          f.status = 'success'
          f.progress = 100
        }
      } catch (e) {
        f.status = 'failed'
        f.error = e.response?.data?.detail
          || (e.code === 'ECONNABORTED' || e.message?.includes('timeout') ? '处理超时（向量化耗时过长），可重试' : '上传失败')
      }
    }
  }
  await Promise.all(Array.from({ length: Math.min(CONCURRENCY, files.length) }, worker))
  // 终止后，把仍在排队的文件标记为已取消
  if (cancelRequested.value) {
    files.forEach(f => { if (f.status === 'pending') f.status = 'cancelled' })
  }
  uploading.value = false
  stoppingBatch.value = false
  if (cancelRequested.value) {
    ElMessage.warning(`已停止上传：成功 ${batchSuccessCount.value} 个，失败 ${batchFailedCount.value} 个，取消 ${batchCancelledCount.value} 个`)
    refreshData()
  } else if (batchFailedCount.value === 0 && batchDuplicateCount.value === 0) {
    ElMessage.success(`全部 ${batchSuccessCount.value} 个文件上传完成`)
    batchUploadVisible.value = false
    refreshData()
  } else {
    ElMessage.warning(`上传完成：成功 ${batchSuccessCount.value} 个，已存在跳过 ${batchDuplicateCount.value} 个${batchFailedCount.value ? `，失败 ${batchFailedCount.value} 个` : ''}`)
    refreshData()
  }
}

// 终止批量上传：已开始处理的继续完成，未开始的立即标记为已取消
const stopBatchUpload = () => {
  if (!batchUploading.value) return
  cancelRequested.value = true
  stoppingBatch.value = true
  // 排队中的文件立即置为已取消（无需等待正在处理的文件跑完）
  batchFiles.value.forEach(f => { if (f.status === 'pending') f.status = 'cancelled' })
  ElMessage.info('正在停止…正在处理的文件会继续完成，未开始的将取消')
}

// 仅重试失败的文件：把失败的重新置为排队，成功/取消的保持不动
const retryFailedBatch = () => {
  batchFiles.value.forEach(f => { if (f.status === 'failed') { f.status = 'pending'; f.error = ''; f.progress = 0 } })
  uploadBatchFiles()
}

// ---------- 批量操作 ----------
const batchToggleSelected = async (enabled) => {
  const ids = selectedRows.value.map(r => r.document_id)
  if (!ids.length) return
  try {
    const res = await knowledgeApi.batchToggle({ document_ids: ids, enabled })
    ElMessage.success(`已${enabled ? '启用' : '禁用'} ${res.updated} 个文档`)
    selectedRows.value = []
    loadDocuments()
  } catch (e) {
    ElMessage.error('批量更新状态失败')
  }
}

const batchDeleteSelected = async () => {
  const ids = selectedRows.value.map(r => r.document_id)
  if (!ids.length) return
  try {
    await ElMessageBox.confirm(`确定删除选中的 ${ids.length} 个文档？删除后不可恢复。`, '批量删除确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    const res = await knowledgeApi.batchDelete({ document_ids: ids })
    ElMessage.success(`已删除 ${res.deleted} 个文档`)
    selectedRows.value = []
    loadDocuments()
    loadStats()
  } catch (e) {
    ElMessage.error('批量删除失败')
  }
}

const openBatchCategoryDialog = () => {
  if (!selectedRows.value.length) return
  batchCatForm.category = ''
  batchCatForm.sub_category = ''
  batchCategoryVisible.value = true
}

const submitBatchCategory = async () => {
  if (!batchCatForm.category) {
    ElMessage.warning('请选择目标分类')
    return
  }
  const ids = selectedRows.value.map(r => r.document_id)
  submitting.value = true
  try {
    const res = await knowledgeApi.batchCategory({
      document_ids: ids,
      category: batchCatForm.category,
      sub_category: batchCatForm.sub_category || '',
    })
    ElMessage.success(`已更新 ${res.updated} 个文档的分类`)
    batchCategoryVisible.value = false
    selectedRows.value = []
    loadDocuments()
    loadStats()
  } catch (e) {
    ElMessage.error('批量修改分类失败')
  } finally {
    submitting.value = false
  }
}

const previewDocument = async (row) => {
  previewLoading.value = true
  previewVisible.value = true
  previewDoc.value = row
  previewInfo.value = null
  previewError.value = ''
  try {
    // 拉取文档详情 + 预览策略（并行）
    const [detail, fileInfo] = await Promise.all([
      knowledgeApi.getPreview(row.document_id).catch(() => row),
      knowledgeApi.getFilePreview(row.document_id).catch(() => null),
    ])
    previewDoc.value = detail
    previewInfo.value = fileInfo
    if (!fileInfo) previewError.value = '无法加载文件预览信息'
  } catch (e) {
    previewError.value = e.message || '加载预览失败'
  } finally {
    previewLoading.value = false
  }
}

const downloadUrl = computed(() => {
  return previewDoc.value?.document_id
    ? knowledgeApi.getDownloadUrl(previewDoc.value.document_id)
    : ''
})

const downloadPDF = () => {
  if (previewDoc.value?.document_id) {
    // 统一调用 /download 端点，支持任意文件类型下载
    window.open(knowledgeApi.getDownloadUrl(previewDoc.value.document_id), '_blank')
  }
}

const toggleDocument = async (row) => {
  try {
    await knowledgeApi.toggle(row.document_id)
    ElMessage.success(row.enabled ? '已禁用' : '已启用')
    loadDocuments()
    loadStats()
  } catch (e) {
    ElMessage.error('操作失败')
  }
}

const deleteDocument = async (row) => {
  try {
    await ElMessageBox.confirm(`确定删除文档「${displayName(row)}」吗？`, '确认删除', { type: 'warning' })
    await knowledgeApi.delete(row.document_id)
    ElMessage.success('删除成功')
    loadDocuments()
    loadStats()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

const submitForm = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingDoc.value) {
        await knowledgeApi.update(editingDoc.value.document_id, form)
        ElMessage.success('更新成功')
      } else {
        await knowledgeApi.create(form)
        ElMessage.success('创建成功')
      }
      dialogVisible.value = false
      loadDocuments()
      loadStats()
    } catch (e) {
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const refreshData = () => {
  loadDocuments()
  loadStats()
}

onMounted(() => {
  loadDocuments()
  loadStats()
})
</script>

<style scoped lang="scss">
.knowledge-hub {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  h2 { margin: 0; font-size: 20px; }
}

/* 四个统计值合并成一条指标带，不再是四张 el-card 并排 */
.stats-row {
  display: grid !important;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0;
  margin: 0 0 20px !important;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  overflow: hidden;

  :deep(.el-col) {
    max-width: none;
    flex: none;
    padding: 0 !important;
  }
}

.stat-card {
  height: 100%;
  border: none !important;
  border-left: 1px solid var(--color-border) !important;
  border-radius: 0 !important;
  box-shadow: none !important;
  background: transparent !important;
  text-align: left;

  :deep(.el-card__body) { padding: 18px 22px !important; }

  .stat-value {
    font-family: var(--font-serif);
    font-size: 30px;
    font-weight: var(--weight-semibold);
    line-height: 1.1;
    color: var(--color-text-primary);
    font-variant-numeric: tabular-nums;
  }
  .stat-value.success { color: var(--color-text-primary); }
  .stat-value.warning { color: var(--color-primary); }
  .stat-label { color: var(--color-text-secondary); font-size: var(--text-xs); margin-top: 4px; }
}
.stats-row :deep(.el-col:first-child) .stat-card { border-left: none !important; }

.filter-card {
  margin-bottom: 16px;
}

/* 筛选控件宽度：桌面固定宽度，窄屏铺满不遮挡文字 */
.filter-form {
  :deep(.el-form-item) {
    margin-right: 16px;
    margin-bottom: 12px;
  }
  :deep(.filter-input) { width: 220px; }
  :deep(.filter-select) { width: 150px; }

  @media (max-width: 900px) {
    :deep(.el-form-item) {
      display: flex;
      width: 100%;
      margin-right: 0;
    }
    :deep(.el-form-item__label) {
      width: 76px !important;
      flex-shrink: 0;
      justify-content: flex-start;
    }
    :deep(.el-form-item__content) { flex: 1; }
    :deep(.filter-input), :deep(.filter-select) { width: 100% !important; }
  }
}

.content-preview {
  color: var(--ink-2);
  font-size: 13px;
}

.pagination {
  margin-top: 16px;
  justify-content: flex-end;
}

.selected-file {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 13px;
  color: var(--ink-2);
}

/* 文件列表「展开全部/收起」 */
.batch-more-toggle {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  padding: 9px 12px;
  font-size: 13px;
  color: var(--color-primary, var(--color-primary));
  cursor: pointer;
  user-select: none;
  transition: background 0.2s ease;

  &:hover {
    background: var(--color-surface-muted);
  }
}

.phase-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: var(--ink-4);
  margin-top: 6px;
}

.vectorizing-text {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-sage);
}

@keyframes indeterminate-slide {
  0% { transform: translateX(-100%); }
  100% { transform: translateX(350%); }
}

.preview-content {
  .preview-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 16px;
    h3 { margin: 0; }
  }
  .pdf-preview-container {
    border: 1px solid var(--color-border);
    border-radius: 4px;
    overflow: hidden;
    margin-bottom: 12px;
  }
  .pdf-iframe {
    width: 100%;
    height: 500px;
    border: none;
  }
  .pdf-preview-note {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 8px 12px;
    background: var(--color-surface-muted);
    font-size: 12px;
    color: var(--ink-4);
  }
  .preview-body {
    pre {
      white-space: pre-wrap;
      word-break: break-all;
      background: var(--color-surface-muted);
      padding: 16px;
      border-radius: 4px;
      max-height: 400px;
      overflow-y: auto;
    }
  }
  .preview-footer {
    margin-top: 12px;
    color: var(--ink-4);
    font-size: 12px;
    text-align: right;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .preview-download {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    height: 30vh;
    color: var(--ink-4);
  }
}
</style>
