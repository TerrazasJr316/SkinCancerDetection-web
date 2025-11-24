// Detectar URL automáticamente
const API_BASE_URL = window.location.origin;

const btnSearch = document.getElementById('btn-search');
const btnRandom = document.getElementById('btn-random');
const btnRandomTumor = document.getElementById('btn-random-tumor');
const inputId = document.getElementById('image-id-input');
const resultsArea = document.getElementById('results-area');
const loading = document.getElementById('loading');
const errorMsg = document.getElementById('error-msg');

btnSearch.addEventListener('click', () => {
    const id = inputId.value;
    if (id === '' || id < 0) {
        showError("Ingresa un ID válido.");
        return;
    }
    fetchData(`/api/image/index/${id}/`);
});

btnRandom.addEventListener('click', () => {
    fetchData(`/api/images/random/1/`, true);
});

btnRandomTumor.addEventListener('click', () => {
    fetchData(`/api/images/random_tumor/1/`, true);
});

async function fetchData(endpoint, isRandom = false) {
    showLoading();
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`);
        if (!response.ok) throw new Error("Error al obtener datos. Verifica el ID o la conexión.");
        
        let data = await response.json();
        if (Array.isArray(data)) data = data[0]; // Tomar el primero si devuelve lista

        renderTomas(data);
    } catch (error) {
        showError(error.message);
    }
}

function renderTomas(data) {
    loading.classList.add('hidden');
    errorMsg.classList.add('hidden');
    resultsArea.classList.remove('hidden');

    // Datos Informativos
    document.getElementById('patient-id-display').textContent = `Toma ID: ${data.patient_id}`;
    if(data.image_id) {
        document.getElementById('isic-id-display').textContent = `ISIC ID: ${data.image_id}`;
    }

    // Predicciones (Vienen pre-calculadas de Mongo)
    const resnetVal = (data.prediction_resnet50['1'] * 100).toFixed(2);
    const alexnetVal = (data.prediction_alexnet['1'] * 100).toFixed(2);
    
    // Estilizar según gravedad
    const elRes = document.getElementById('pred-resnet');
    elRes.textContent = `ResNet50: ${resnetVal}% Prob. Cáncer`;
    elRes.style.color = resnetVal > 50 ? '#c0392b' : '#27ae60';

    document.getElementById('pred-alexnet').textContent = `AlexNet: ${alexnetVal}%`;

    // Contextos Canvas
    const ctxOriginal = document.getElementById('canvas-mri').getContext('2d');
    const ctxMask = document.getElementById('canvas-mask').getContext('2d');
    const ctxOverlay = document.getElementById('canvas-overlay').getContext('2d');

    // Dibujar (Nota: data.mri_image_64x64 es array de pixeles [64][64][3])
    drawToCanvas(ctxOriginal, data.mri_image_64x64, null, 'original');
    drawToCanvas(ctxMask, null, data.mask_image_64x64, 'mask');
    drawToCanvas(ctxOverlay, data.mri_image_64x64, data.mask_image_64x64, 'overlay');
}

function drawToCanvas(ctx, imgData, maskData, mode) {
    const CANVAS_SIZE = 400; 
    ctx.canvas.width = CANVAS_SIZE;
    ctx.canvas.height = CANVAS_SIZE;
    
    // El tamaño de los datos es 64x64 según el script de python
    const dataSize = 64; 
    const scale = CANVAS_SIZE / dataSize;
    
    for (let y = 0; y < dataSize; y++) {
        for (let x = 0; x < dataSize; x++) {
            let r = 0, g = 0, b = 0;
            
            // Obtener pixel original (RGB)
            let imgPixel = [0,0,0];
            if (imgData) imgPixel = imgData[y][x]; // [R, G, B]
            
            // Obtener pixel mascara (RGB, generalmente B&W)
            let maskPixel = [0,0,0];
            if (maskData) maskPixel = maskData[y][x];

            // Lógica de Modos
            if (mode === 'original') {
                r = imgPixel[0]; g = imgPixel[1]; b = imgPixel[2];
            } 
            else if (mode === 'mask') {
                // Si hay algo blanco en la mascara, es ROI
                r = maskPixel[0]; g = maskPixel[1]; b = maskPixel[2];
            } 
            else if (mode === 'overlay') {
                // Si la máscara es brillante (tumor), pintar rojo sobre la original
                if (maskPixel[0] > 100) { 
                    r = 255; g = 0; b = 0; // ROJO PURO
                } else {
                    r = imgPixel[0]; g = imgPixel[1]; b = imgPixel[2];
                }
            }

            ctx.fillStyle = `rgb(${r}, ${g}, ${b})`;
            ctx.fillRect(x * scale, y * scale, scale, scale);
        }
    }
}

function showLoading() {
    loading.classList.remove('hidden');
    resultsArea.classList.add('hidden');
    errorMsg.classList.add('hidden');
}
function showError(msg) {
    loading.classList.add('hidden');
    errorMsg.textContent = msg;
    errorMsg.classList.remove('hidden');
}