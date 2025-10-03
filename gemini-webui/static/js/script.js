// Global variables
let currentTab = 'generate';
let uploadedImages = [];
let currentGenerationId = null;
let pollingInterval = null;
let currentBatchId = null;
let batchPollingInterval = null;
let completedGenerations = new Set();
let batchImages = new Map(); // {generation_index: images}
let selectedImages = new Set();

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    loadSettings();
    updateApiStatus();
    loadHistory();
    
    // Set up keyboard shortcuts
    document.addEventListener('keydown', handleKeyboardShortcuts);
    
    // Set up drag and drop
    setupDragAndDrop();
});

// Keyboard shortcuts
function handleKeyboardShortcuts(e) {
    // Ctrl/Cmd + Enter to generate
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        if (currentTab === 'generate') {
            generateImage();
        } else if (currentTab === 'edit') {
            editImage();
        }
    }
    
    // Escape to close panels
    if (e.key === 'Escape') {
        closeAllPanels();
    }
}

// Drag and drop functionality
function setupDragAndDrop() {
    const uploadArea = document.getElementById('uploadArea');
    
    if (uploadArea) {
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('drag-over');
        });
        
        uploadArea.addEventListener('dragleave', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('drag-over');
        });
        
        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('drag-over');
            
            if (currentTab === 'edit' && e.dataTransfer.files.length > 0) {
                handleImageUpload({ target: { files: e.dataTransfer.files } });
            }
        });
        
        // Click to upload - only if clicking on upload content area
        uploadArea.addEventListener('click', (e) => {
            // Check if we're clicking on the upload content (not on buttons or existing images)
            const uploadContent = document.getElementById('uploadContent');
            const isClickOnUploadContent = uploadContent && uploadContent.contains(e.target);
            const isClickOnUploadArea = e.target === uploadArea;
            
            if (currentTab === 'edit' && (isClickOnUploadContent || isClickOnUploadArea)) {
                // Check if the click target is not a button
                if (!e.target.closest('button')) {
                    document.getElementById('imageUpload').click();
                }
            }
        });
    }
}

// Tab switching
function switchTab(tabName) {
    currentTab = tabName;
    
    // Update tab buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    // Update tab content
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.remove('active');
    });
    document.getElementById(tabName + 'Tab').classList.add('active');
    
    // Clear results when switching tabs
    clearResults();
    clearBatchResults();

    // Clear uploaded images when switching away from edit tab
    if (tabName !== 'edit') {
        clearUploadImages();
    }
}

// Settings panel
function toggleSettings() {
    const panel = document.getElementById('settingsPanel');
    panel.classList.toggle('hidden');
    
    // Hide history panel if open
    document.getElementById('historyPanel').classList.add('hidden');
}

// History panel
function toggleHistory() {
    const panel = document.getElementById('historyPanel');
    panel.classList.toggle('hidden');
    
    // Hide settings panel if open
    document.getElementById('settingsPanel').classList.add('hidden');
    
    // Refresh history when opening
    if (!panel.classList.contains('hidden')) {
        loadHistory();
    }
}

// Close all panels
function closeAllPanels() {
    document.getElementById('settingsPanel').classList.add('hidden');
    document.getElementById('historyPanel').classList.add('hidden');
}

// API Key management
function setApiKey() {
    const apiKey = document.getElementById('apiKey').value.trim();
    
    if (!apiKey) {
        showNotification('请输入 API Key', 'error');
        return;
    }
    
    fetch('/api/set_api_key', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ api_key: apiKey })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showNotification('API Key 设置成功', 'success');
            updateApiStatus();
            saveSettings();
        } else {
            showNotification(data.message, 'error');
        }
    })
    .catch(error => {
        showNotification('设置失败: ' + error.message, 'error');
    });
}

function verifyApi() {
    const apiKey = document.getElementById('apiKey').value.trim();
    
    if (!apiKey) {
        showNotification('请先输入 API Key', 'error');
        return;
    }
    
    updateStatus('正在验证 API...', 'info');
    
    fetch('/api/verify_api', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ api_key: apiKey })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showNotification('API 验证成功', 'success');
            updateApiStatus(true);
        } else {
            showNotification(data.message, 'error');
            updateApiStatus(false);
        }
    })
    .catch(error => {
        showNotification('验证失败: ' + error.message, 'error');
        updateApiStatus(false);
    });
}

// Proxy settings
function setProxy() {
    const proxySettings = {
        enabled: document.getElementById('proxyEnabled').checked,
        http: document.getElementById('proxyHttp').value.trim(),
        https: document.getElementById('proxyHttps').value.trim()
    };
    
    fetch('/api/set_proxy', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(proxySettings)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showNotification('代理设置已保存', 'success');
            saveSettings();
        } else {
            showNotification(data.message, 'error');
        }
    })
    .catch(error => {
        showNotification('设置失败: ' + error.message, 'error');
    });
}

// Image generation
function generateImage() {
    const prompt = document.getElementById('prompt').value.trim();

    if (!prompt) {
        showNotification('请输入图片描述', 'error');
        return;
    }

    // Check if API key is set
    if (!document.getElementById('apiKey').value.trim()) {
        showNotification('请先设置 API Key', 'error');
        toggleSettings();
        return;
    }

    // Show progress
    showProgress();
    updateStatus('正在生成图片...', 'info');

    // Start generation
    fetch('/api/generate_image', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ prompt: prompt })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            currentGenerationId = data.generation_id;
            startPolling();
        } else {
            showNotification(data.message, 'error');
            hideProgress();
            updateStatus('生成失败', 'error');
        }
    })
    .catch(error => {
        showNotification('生成失败: ' + error.message, 'error');
        hideProgress();
        updateStatus('生成失败', 'error');
    });
}

// Concurrent image generation
function generateConcurrentImages() {
    const prompt = document.getElementById('prompt').value.trim();
    const numImages = parseInt(document.getElementById('numImages').value);

    if (!prompt) {
        showNotification('请输入图片描述', 'error');
        return;
    }

    // Check if API key is set
    if (!document.getElementById('apiKey').value.trim()) {
        showNotification('请先设置 API Key', 'error');
        toggleSettings();
        return;
    }

    // Reset batch state
    currentBatchId = null;
    completedGenerations.clear();
    batchImages.clear();
    selectedImages.clear();

    // Show batch progress
    showBatchProgress();
    setupIndividualProgressDisplays(numImages);
    updateStatus(`正在并发生成 ${numImages} 张图片...`, 'info');

    // Start concurrent generation
    fetch('/api/generate_concurrent_images', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            prompt: prompt,
            num_images: numImages
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            currentBatchId = data.batch_id;
            startBatchPolling();
        } else {
            showNotification(data.message, 'error');
            hideBatchProgress();
            updateStatus('并发生成失败', 'error');
        }
    })
    .catch(error => {
        showNotification('并发生成失败: ' + error.message, 'error');
        hideBatchProgress();
        updateStatus('并发生成失败', 'error');
    });
}

// Image editing
function editImage() {
    const prompt = document.getElementById('editPrompt').value.trim();
    
    if (!prompt) {
        showNotification('请输入编辑描述', 'error');
        return;
    }
    
    if (uploadedImages.length === 0) {
        showNotification('请先上传要编辑的图片', 'error');
        return;
    }
    
    // Check if API key is set
    if (!document.getElementById('apiKey').value.trim()) {
        showNotification('请先设置 API Key', 'error');
        toggleSettings();
        return;
    }
    
    // Show progress
    showProgress();
    updateStatus('正在编辑图片...', 'info');
    
    // Create form data
    const formData = new FormData();
    formData.append('prompt', prompt);
    
    // Add images from uploadedImages array
    uploadedImages.forEach(image => {
        if (image.file) {
            formData.append('images', image.file);
        }
    });
    
    // Start editing
    fetch('/api/edit_image', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            currentGenerationId = data.generation_id;
            startPolling();
        } else {
            showNotification(data.message, 'error');
            hideProgress();
            updateStatus('编辑失败', 'error');
        }
    })
    .catch(error => {
        showNotification('编辑失败: ' + error.message, 'error');
        hideProgress();
        updateStatus('编辑失败', 'error');
    });
}

// Concurrent image editing
function editConcurrentImages() {
    const prompt = document.getElementById('editPrompt').value.trim();
    const numEdits = parseInt(document.getElementById('numEdits').value);

    if (!prompt) {
        showNotification('请输入编辑描述', 'error');
        return;
    }

    if (uploadedImages.length === 0) {
        showNotification('请先上传要编辑的图片', 'error');
        return;
    }

    // Check if API key is set
    if (!document.getElementById('apiKey').value.trim()) {
        showNotification('请先设置 API Key', 'error');
        toggleSettings();
        return;
    }

    // Reset batch state
    currentBatchId = null;
    completedGenerations.clear();
    batchImages.clear();
    selectedImages.clear();

    // Show batch progress
    showBatchProgress();
    setupIndividualProgressDisplays(numEdits);
    updateStatus(`正在并发编辑 ${numEdits} 个版本...`, 'info');

    // Create form data
    const formData = new FormData();
    formData.append('prompt', prompt);
    formData.append('num_edits', numEdits);

    // Add images from uploadedImages array
    uploadedImages.forEach(image => {
        if (image.file) {
            formData.append('images', image.file);
        }
    });

    // Start concurrent editing
    fetch('/api/edit_concurrent_images', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            currentBatchId = data.batch_id;
            startBatchPolling();
        } else {
            showNotification(data.message, 'error');
            hideBatchProgress();
            updateStatus('并发编辑失败', 'error');
        }
    })
    .catch(error => {
        showNotification('并发编辑失败: ' + error.message, 'error');
        hideBatchProgress();
        updateStatus('并发编辑失败', 'error');
    });
}

// Image upload handling
function handleImageUpload(event) {
    const files = event.target.files;
    const uploadContent = document.getElementById('uploadContent');
    const uploadPreview = document.getElementById('uploadPreview');
    const uploadInfo = document.getElementById('uploadInfo');
    
    if (files.length === 0) {
        return;
    }
    
    // Validate files
    let validImages = 0;
    let invalidFiles = 0;
    const maxSize = 10 * 1024 * 1024; // 10MB limit
    
    for (let file of files) {
        if (!file.type.startsWith('image/')) {
            invalidFiles++;
            continue;
        }
        if (file.size > maxSize) {
            invalidFiles++;
            continue;
        }
        validImages++;
    }
    
    if (validImages === 0) {
        showNotification('请选择有效的图片文件', 'error');
        // Reset file input
        event.target.value = '';
        return;
    }
    
    if (invalidFiles > 0) {
        showNotification(`${invalidFiles} 个文件被跳过（不支持或超过大小限制）`, 'warning');
    }
    
    // Clear existing data - only if this is the first upload
    if (uploadedImages.length === 0) {
        uploadedImages = [];
        uploadPreview.innerHTML = '';
    }
    
    // Show preview mode
    uploadContent.classList.add('hide');
    uploadPreview.classList.add('show');
    
    // Create preview grid if it doesn't exist
    let previewGrid = uploadPreview.querySelector('.upload-preview-grid');
    if (!previewGrid) {
        previewGrid = document.createElement('div');
        previewGrid.className = 'upload-preview-grid';
        uploadPreview.appendChild(previewGrid);
    }
    
    // Remove existing action buttons if they exist
    const existingActions = uploadPreview.querySelector('.upload-actions');
    if (existingActions) {
        existingActions.remove();
    }
    
    // Process each valid file
    let processedImages = 0;
    for (let i = 0; i < files.length; i++) {
        const file = files[i];
        if (file.type.startsWith('image/') && file.size <= maxSize) {
            const reader = new FileReader();
            reader.onload = function(e) {
                processedImages++;
                const currentIndex = uploadedImages.length;
                const previewItem = document.createElement('div');
                previewItem.className = 'upload-preview-item';
                previewItem.innerHTML = `
                    <img src="${e.target.result}" alt="Preview ${currentIndex + 1}">
                    <button class="remove-btn" onclick="removeUploadedImage(${currentIndex}); event.stopPropagation();" title="删除图片">
                        <i class="fas fa-times"></i>
                    </button>
                `;
                previewGrid.appendChild(previewItem);
                uploadedImages.push({
                    data: e.target.result,
                    file: file,
                    index: currentIndex
                });
                
                // Update info when all images are processed
                if (processedImages === validImages) {
                    updateUploadInfo();
                    // Add action buttons after all images are processed
                    addUploadActionButtons(uploadPreview);
                }
            };
            reader.onerror = function() {
                console.error('Error reading file:', file.name);
                processedImages++;
            };
            reader.readAsDataURL(file);
        }
    }
    
    // Reset file input value to allow selecting the same file again
    event.target.value = '';
    
    showNotification(`已添加 ${validImages} 张图片`, 'success');
}

// Helper function to add action buttons
function addUploadActionButtons(uploadPreview) {
    // Remove existing action buttons if they exist
    const existingActions = uploadPreview.querySelector('.upload-actions');
    if (existingActions) {
        existingActions.remove();
    }
    
    const actionsDiv = document.createElement('div');
    actionsDiv.className = 'upload-actions';
    actionsDiv.innerHTML = `
        <button class="btn btn-primary" onclick="addMoreImages(event)">
            <i class="fas fa-plus"></i> 添加更多图片
        </button>
        <button class="btn btn-secondary" onclick="clearLastImage(event)">
            <i class="fas fa-undo"></i> 清除最后一张
        </button>
        <button class="btn btn-danger" onclick="clearUploadImages(event)">
            <i class="fas fa-trash"></i> 清空所有
        </button>
    `;
    uploadPreview.appendChild(actionsDiv);
}

function updateUploadInfo() {
    const uploadInfo = document.getElementById('uploadInfo');
    const totalSize = uploadedImages.reduce((sum, img) => sum + img.file.size, 0);
    
    uploadInfo.innerHTML = `
        <i class="fas fa-info-circle"></i> 
        已选择 ${uploadedImages.length} 张图片
        (总大小: ${formatFileSize(totalSize)})
    `;
}

function removeUploadedImage(index) {
    // Remove from uploadedImages array
    uploadedImages.splice(index, 1);
    
    // Refresh the display
    refreshUploadPreview();
}

function addMoreImages(event) {
    event.stopPropagation();
    document.getElementById('imageUpload').click();
}

function clearLastImage(event) {
    if (event) {
        event.stopPropagation();
    }
    if (uploadedImages.length > 0) {
        uploadedImages.pop();
        refreshUploadPreview();
        showNotification('已删除最后一张图片', 'info');
    }
}

function clearUploadImages(event) {
    if (event) {
        event.stopPropagation();
    }
    uploadedImages = [];
    document.getElementById('uploadContent').classList.remove('hide');
    document.getElementById('uploadPreview').classList.remove('show');
    document.getElementById('uploadPreview').innerHTML = '';
    document.getElementById('uploadInfo').innerHTML = '';
    document.getElementById('imageUpload').value = '';
    
    showNotification('已清空所有图片', 'info');
}

function refreshUploadPreview() {
    const uploadPreview = document.getElementById('uploadPreview');
    
    if (uploadedImages.length === 0) {
        // If no images left, show upload content
        document.getElementById('uploadContent').classList.remove('hide');
        uploadPreview.classList.remove('show');
        uploadPreview.innerHTML = '';
        document.getElementById('uploadInfo').innerHTML = '';
        document.getElementById('imageUpload').value = '';
        return;
    }
    
    // Recreate preview
    uploadPreview.innerHTML = '';
    
    const previewGrid = document.createElement('div');
    previewGrid.className = 'upload-preview-grid';
    
    uploadedImages.forEach((image, index) => {
        const previewItem = document.createElement('div');
        previewItem.className = 'upload-preview-item';
        previewItem.innerHTML = `
            <img src="${image.data}" alt="Preview ${index + 1}">
            <button class="remove-btn" onclick="removeUploadedImage(${index}); event.stopPropagation();" title="删除图片">
                <i class="fas fa-times"></i>
            </button>
        `;
        previewGrid.appendChild(previewItem);
    });
    
    uploadPreview.appendChild(previewGrid);
    
    // Add action buttons using helper function
    addUploadActionButtons(uploadPreview);
    
    // Update info
    updateUploadInfo();
}

// Helper function to calculate total file size
function getTotalFileSize(files) {
    let total = 0;
    for (let file of files) {
        total += file.size;
    }
    return total;
}

// Legacy removeImage function for backward compatibility
function removeImage(index) {
    removeUploadedImage(index);
}

// Progress tracking
function showProgress() {
    document.getElementById('progressSection').classList.remove('hidden');
    document.getElementById('resultsSection').classList.add('hidden');
    updateProgress(0, '正在初始化...');
}

function hideProgress() {
    document.getElementById('progressSection').classList.add('hidden');
}

function updateProgress(percent, message) {
    document.getElementById('progressFill').style.width = percent + '%';
    document.getElementById('progressText').textContent = message;
}

// Batch progress tracking
function showBatchProgress() {
    document.getElementById('batchProgressSection').classList.remove('hidden');
    document.getElementById('resultsSection').classList.add('hidden');
    updateBatchProgress(0, 0, '正在初始化批量生成...');
}

function hideBatchProgress() {
    document.getElementById('batchProgressSection').classList.add('hidden');
}

function updateBatchProgress(completed, total, message) {
    const progressPercent = total > 0 ? (completed / total) * 100 : 0;
    document.getElementById('batchProgressFill').style.width = progressPercent + '%';
    document.getElementById('batchProgressText').textContent = `${completed}/${total} 完成 - ${message}`;
}

function setupIndividualProgressDisplays(numGenerations) {
    const container = document.getElementById('individualProgressContainer');
    container.innerHTML = '';

    for (let i = 0; i < numGenerations; i++) {
        const progressItem = document.createElement('div');
        progressItem.className = 'individual-progress-item';
        progressItem.id = `individualProgress_${i}`;
        progressItem.innerHTML = `
            <div class="individual-progress-info">
                <span class="individual-progress-title">生成 ${i + 1}</span>
                <span class="individual-progress-status">等待中</span>
            </div>
            <div class="individual-progress-bar">
                <div class="individual-progress-fill" style="width: 0%"></div>
            </div>
            <div class="individual-progress-images" id="individualImages_${i}"></div>
        `;
        container.appendChild(progressItem);
    }
}

function updateIndividualProgress(index, status, progress = 0, message = '', images = []) {
    const progressItem = document.getElementById(`individualProgress_${index}`);
    if (!progressItem) return;

    const statusElement = progressItem.querySelector('.individual-progress-status');
    const progressFill = progressItem.querySelector('.individual-progress-fill');
    const imagesContainer = document.getElementById(`individualImages_${index}`);

    statusElement.textContent = message || status;
    progressFill.style.width = progress + '%';

    // Add images when completed
    if (images && images.length > 0) {
        imagesContainer.innerHTML = '';
        images.forEach((image, imgIndex) => {
            const imgElement = document.createElement('img');
            imgElement.src = image.base64;
            imgElement.alt = `生成 ${index + 1} - 图片 ${imgIndex + 1}`;
            imgElement.className = 'individual-result-image';
            imgElement.onclick = () => viewImage(image.base64);
            imagesContainer.appendChild(imgElement);
        });
    }
}

// Polling for generation status
function startPolling() {
    if (pollingInterval) {
        clearInterval(pollingInterval);
    }
    
    pollingInterval = setInterval(() => {
        fetch(`/api/generation_status/${currentGenerationId}`)
        .then(response => response.json())
        .then(data => {
            if (data.status) {
                updateProgress(data.progress, data.message);
                
                if (data.status === 'completed') {
                    clearInterval(pollingInterval);
                    hideProgress();
                    showResults(data.images);
                    updateStatus('生成完成', 'success');
                    loadHistory(); // Refresh history
                } else if (data.status === 'error') {
                    clearInterval(pollingInterval);
                    hideProgress();
                    showNotification(data.message, 'error');
                    updateStatus('生成失败', 'error');
                }
            }
        })
        .catch(error => {
            console.error('Error polling status:', error);
        });
    }, 1000);
}

// Batch polling for concurrent generations
function startBatchPolling() {
    if (batchPollingInterval) {
        clearInterval(batchPollingInterval);
    }

    batchPollingInterval = setInterval(() => {
        fetch(`/api/batch_status/${currentBatchId}`)
        .then(response => response.json())
        .then(data => {
            if (data.batch_id) {
                updateBatchProgress(data.completed_generations, data.total_generations, data.batch_status);

                // Update individual progress displays
                Object.values(data.generations).forEach(gen => {
                    if (gen.generation_index !== undefined) {
                        updateIndividualProgress(
                            gen.generation_index,
                            gen.status,
                            gen.progress,
                            gen.message,
                            gen.images
                        );
                    }
                });

                // Show download buttons when there are completed images
                if (data.completed_images && data.completed_images.length > 0) {
                    document.getElementById('downloadCurrentBatchBtn').style.display = 'inline-block';
                }

                if (data.batch_status === 'completed' || data.batch_status === 'partially_completed' || data.batch_status === 'failed') {
                    clearInterval(batchPollingInterval);
                    hideBatchProgress();
                    showBatchResults(data.completed_images);
                    updateStatus('批量生成完成', 'success');
                    loadHistory(); // Refresh history

                    // Show download all button
                    if (data.completed_images && data.completed_images.length > 0) {
                        document.getElementById('downloadCompleteBatchBtn').style.display = 'inline-block';
                    }
                }
            } else {
                showNotification(data.message, 'error');
                clearInterval(batchPollingInterval);
                hideBatchProgress();
                updateStatus('批量生成失败', 'error');
            }
        })
        .catch(error => {
            console.error('Error polling batch status:', error);
        });
    }, 1000);
}

// Results display
function showResults(images) {
    const container = document.getElementById('resultsContainer');
    container.innerHTML = '';
    
    images.forEach((image, index) => {
        const resultItem = document.createElement('div');
        resultItem.className = 'result-item';
        resultItem.innerHTML = `
            <img src="${image.base64}" alt="Generated Image ${index + 1}">
            <div class="result-actions">
                <button class="btn btn-primary" onclick="downloadImage('${image.filename}')">
                    <i class="fas fa-download"></i> 下载
                </button>
                <button class="btn btn-secondary" onclick="copyImage('${image.base64}')">
                    <i class="fas fa-copy"></i> 复制
                </button>
            </div>
        `;
        container.appendChild(resultItem);
    });
    
    document.getElementById('resultsSection').classList.remove('hidden');
}

function clearResults() {
    document.getElementById('resultsSection').classList.add('hidden');
    document.getElementById('resultsContainer').innerHTML = '';
    document.getElementById('resultsActions').style.display = 'none';
    selectedImages.clear();
}

function clearBatchResults() {
    // Stop batch polling if active
    if (batchPollingInterval) {
        clearInterval(batchPollingInterval);
        batchPollingInterval = null;
    }

    // Hide batch progress and reset UI
    hideBatchProgress();

    // Reset batch state
    currentBatchId = null;
    completedGenerations.clear();
    batchImages.clear();
    selectedImages.clear();

    // Hide download buttons
    document.getElementById('downloadCurrentBatchBtn').style.display = 'none';
    document.getElementById('downloadCompleteBatchBtn').style.display = 'none';
}

function showBatchResults(images) {
    const container = document.getElementById('resultsContainer');
    container.innerHTML = '';

    if (!images || images.length === 0) {
        container.innerHTML = '<p style="text-align: center; color: #718096;">没有生成的图片</p>';
        return;
    }

    // Group images by generation index
    const groupedImages = {};
    images.forEach(image => {
        const index = image.generation_index || 0;
        if (!groupedImages[index]) {
            groupedImages[index] = [];
        }
        groupedImages[index].push(image);
    });

    // Display grouped images
    Object.entries(groupedImages).forEach(([index, imageGroup]) => {
        const groupContainer = document.createElement('div');
        groupContainer.className = 'result-group';

        const groupTitle = document.createElement('h4');
        groupTitle.textContent = `生成 ${parseInt(index) + 1}`;
        groupTitle.style.marginBottom = '10px';
        groupContainer.appendChild(groupTitle);

        const imagesContainer = document.createElement('div');
        imagesContainer.className = 'result-images-group';

        imageGroup.forEach((image, imgIndex) => {
            const resultItem = document.createElement('div');
            resultItem.className = 'result-item';

            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.className = 'result-checkbox';
            checkbox.value = image.filename;
            checkbox.onchange = () => toggleImageSelection(image.filename, checkbox.checked);

            const imgElement = document.createElement('img');
            imgElement.src = image.base64;
            imgElement.alt = `生成 ${parseInt(index) + 1} - 图片 ${imgIndex + 1}`;
            imgElement.onclick = () => viewImage(image.base64);

            const imageInfo = document.createElement('div');
            imageInfo.className = 'result-info';
            imageInfo.innerHTML = `
                <span class="result-index">图片 ${imgIndex + 1}</span>
                <button class="btn btn-small btn-primary" onclick="downloadImage('${image.filename}')">
                    <i class="fas fa-download"></i> 下载
                </button>
            `;

            resultItem.appendChild(checkbox);
            resultItem.appendChild(imgElement);
            resultItem.appendChild(imageInfo);
            imagesContainer.appendChild(resultItem);
        });

        groupContainer.appendChild(imagesContainer);
        container.appendChild(groupContainer);
    });

    document.getElementById('resultsSection').classList.remove('hidden');
    document.getElementById('resultsActions').style.display = 'block';
}

// Image actions
function downloadImage(filename) {
    window.open(`/api/download/${filename}`, '_blank');
}

function viewImage(base64Data) {
    window.open(base64Data, '_blank');
}

function toggleImageSelection(filename, isSelected) {
    if (isSelected) {
        selectedImages.add(filename);
    } else {
        selectedImages.delete(filename);
    }
}

function downloadSelectedImages() {
    if (selectedImages.size === 0) {
        showNotification('请先选择要下载的图片', 'warning');
        return;
    }

    selectedImages.forEach(filename => {
        downloadImage(filename);
    });
}

function downloadAllResults() {
    if (!currentBatchId) {
        showNotification('没有可下载的批量图片', 'warning');
        return;
    }
    window.open(`/api/download_batch/${currentBatchId}`, '_blank');
}

function downloadCurrentBatch() {
    if (!currentBatchId) {
        showNotification('没有可下载的批量图片', 'warning');
        return;
    }
    window.open(`/api/download_batch/${currentBatchId}`, '_blank');
}

function downloadCompleteBatch() {
    if (!currentBatchId) {
        showNotification('没有可下载的批量图片', 'warning');
        return;
    }
    window.open(`/api/download_batch/${currentBatchId}`, '_blank');
}

function copyImage(base64Data) {
    // Create a temporary image element
    const img = new Image();
    img.onload = function() {
        const canvas = document.createElement('canvas');
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0);
        
        canvas.toBlob(function(blob) {
            const item = new ClipboardItem({ 'image/png': blob });
            navigator.clipboard.write([item]).then(function() {
                showNotification('图片已复制到剪贴板', 'success');
            }).catch(function(error) {
                showNotification('复制失败: ' + error.message, 'error');
            });
        });
    };
    img.src = base64Data;
}

// History management
function loadHistory() {
    fetch('/api/history')
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            displayHistory(data.history);
        }
    })
    .catch(error => {
        console.error('Error loading history:', error);
    });
}

function displayHistory(history) {
    const historyList = document.getElementById('historyList');
    historyList.innerHTML = '';

    if (history.length === 0) {
        historyList.innerHTML = '<p style="text-align: center; color: #718096;">暂无历史记录</p>';
        return;
    }

    history.forEach(item => {
        const historyItem = document.createElement('div');
        historyItem.className = 'history-item';

        let typeText = '';
        switch (item.type) {
            case 'text2image':
                typeText = '文生图';
                break;
            case 'image_edit':
                typeText = '图片编辑';
                break;
            case 'concurrent_text2image':
                typeText = `并发生图 (${item.num_generations || 0}张)`;
                break;
            case 'concurrent_image_edit':
                typeText = `并发编辑 (${item.num_generations || 0}个版本)`;
                break;
            default:
                typeText = '未知类型';
        }

        const timestamp = new Date(item.timestamp).toLocaleString('zh-CN');

        let imagePreview = '';
        let images = [];

        // Get images based on type
        if (item.type === 'text2image' || item.type === 'concurrent_text2image') {
            images = item.images || [];
        } else if (item.type === 'image_edit' || item.type === 'concurrent_image_edit') {
            images = item.edited_images || [];
        }

        if (images && images.length > 0) {
            // Limit preview to first 6 images
            const previewImages = images.slice(0, 6);
            imagePreview = '<div class="history-images">';
            previewImages.forEach((image, index) => {
                const generationInfo = image.generation_index !== undefined ?
                    ` (生成${image.generation_index + 1})` : '';
                imagePreview += `<img src="${image.base64}" alt="Result ${index + 1}${generationInfo}" onclick="viewHistoryImage('${image.base64}')" title="生成${(image.generation_index || 0) + 1} - 图片${index + 1}">`;
            });

            // Show count if there are more images
            if (images.length > 6) {
                imagePreview += `<div class="history-more">+${images.length - 6} 更多图片</div>`;
            }

            imagePreview += '</div>';
        }

        // Add additional info for concurrent operations
        let additionalInfo = '';
        if (item.type === 'concurrent_text2image' || item.type === 'concurrent_image_edit') {
            additionalInfo = `<div class="history-concurrent-info">
                <span>并发数量: ${item.num_generations || 0}</span>
                <span>实际生成: ${images.length}张</span>
            </div>`;
        }

        historyItem.innerHTML = `
            <h4>${typeText}</h4>
            <div class="history-meta">
                <span>${timestamp}</span>
                <span>用时: ${Math.round(item.generation_time)}秒</span>
            </div>
            ${additionalInfo}
            <p>${item.prompt}</p>
            ${imagePreview}
        `;

        historyList.appendChild(historyItem);
    });
}

function clearHistory() {
    if (confirm('确定要清空所有历史记录吗？')) {
        fetch('/api/clear_history', {
            method: 'POST'
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showNotification('历史记录已清空', 'success');
                loadHistory();
            } else {
                showNotification(data.message, 'error');
            }
        })
        .catch(error => {
            showNotification('清空失败: ' + error.message, 'error');
        });
    }
}

function viewHistoryImage(base64Data) {
    window.open(base64Data, '_blank');
}

// Settings management
function saveSettings() {
    const settings = {
        apiKey: document.getElementById('apiKey').value,
        proxyEnabled: document.getElementById('proxyEnabled').checked,
        proxyHttp: document.getElementById('proxyHttp').value,
        proxyHttps: document.getElementById('proxyHttps').value
    };
    localStorage.setItem('geminiSettings', JSON.stringify(settings));
}

function loadSettings() {
    const saved = localStorage.getItem('geminiSettings');
    if (saved) {
        const settings = JSON.parse(saved);
        document.getElementById('apiKey').value = settings.apiKey || '';
        document.getElementById('proxyEnabled').checked = settings.proxyEnabled || false;
        document.getElementById('proxyHttp').value = settings.proxyHttp || '';
        document.getElementById('proxyHttps').value = settings.proxyHttps || '';
    }
}

// Status management
function updateStatus(message, type = 'info') {
    const statusElement = document.getElementById('statusMessage');
    statusElement.textContent = message;
    
    // Update status bar color
    statusElement.className = 'status-message';
    if (type === 'error') {
        statusElement.style.color = '#e53e3e';
    } else if (type === 'success') {
        statusElement.style.color = '#38a169';
    } else {
        statusElement.style.color = '#4a5568';
    }
}

function updateApiStatus(isValid = null) {
    const apiStatus = document.getElementById('apiStatus');
    const apiKey = document.getElementById('apiKey').value.trim();
    
    if (!apiKey) {
        apiStatus.innerHTML = '<i class="fas fa-circle"></i> API 状态: 未设置';
        apiStatus.className = 'api-status';
    } else if (isValid === true) {
        apiStatus.innerHTML = '<i class="fas fa-circle"></i> API 状态: 有效';
        apiStatus.className = 'api-status valid';
    } else if (isValid === false) {
        apiStatus.innerHTML = '<i class="fas fa-circle"></i> API 状态: 无效';
        apiStatus.className = 'api-status invalid';
    } else {
        apiStatus.innerHTML = '<i class="fas fa-circle"></i> API 状态: 已设置';
        apiStatus.className = 'api-status';
    }
}

// Notification system
function showNotification(message, type = 'info') {
    const container = document.getElementById('notificationContainer');
    
    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    
    const title = type === 'success' ? '成功' : type === 'error' ? '错误' : type === 'warning' ? '警告' : '提示';
    
    notification.innerHTML = `
        <div class="notification-title">${title}</div>
        <div class="notification-message">${message}</div>
    `;
    
    container.appendChild(notification);
    
    // Auto-remove after 3 seconds
    setTimeout(() => {
        notification.style.opacity = '0';
        setTimeout(() => {
            container.removeChild(notification);
        }, 300);
    }, 3000);
}

// Utility functions
function formatDate(dateString) {
    return new Date(dateString).toLocaleString('zh-CN');
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Error handling
window.addEventListener('error', function(e) {
    console.error('Global error:', e);
    showNotification('发生错误: ' + e.message, 'error');
});

window.addEventListener('unhandledrejection', function(e) {
    console.error('Unhandled promise rejection:', e);
    showNotification('网络错误: ' + e.reason, 'error');
});