const QR_VERSION = 5;
const QR_SIZE = QR_VERSION * 4 + 17;
const QUIET_ZONE = 4;
const MASK_PATTERN = 0;
const DATA_CODEWORDS = 108;
const EC_CODEWORDS = 26;
const FORMAT_POLY = 0b10100110111;
const FORMAT_MASK = 0b101010000010010;

const EXP_TABLE = new Array(512);
const LOG_TABLE = new Array(256);

let x = 1;
for (let i = 0; i < 255; i += 1) {
  EXP_TABLE[i] = x;
  LOG_TABLE[x] = i;
  x <<= 1;
  if (x & 0x100) {
    x ^= 0x11d;
  }
}
for (let i = 255; i < 512; i += 1) {
  EXP_TABLE[i] = EXP_TABLE[i - 255];
}

function galoisMultiply(a, b) {
  if (a === 0 || b === 0) {
    return 0;
  }
  return EXP_TABLE[LOG_TABLE[a] + LOG_TABLE[b]];
}

function multiplyPolynomial(left, right) {
  const result = new Array(left.length + right.length - 1).fill(0);
  for (let i = 0; i < left.length; i += 1) {
    for (let j = 0; j < right.length; j += 1) {
      result[i + j] ^= galoisMultiply(left[i], right[j]);
    }
  }
  return result;
}

function createGeneratorPolynomial(degree) {
  let polynomial = [1];
  for (let i = 0; i < degree; i += 1) {
    polynomial = multiplyPolynomial(polynomial, [1, EXP_TABLE[i]]);
  }
  return polynomial;
}

function createErrorCorrection(dataCodewords) {
  const generator = createGeneratorPolynomial(EC_CODEWORDS);
  const buffer = dataCodewords.concat(new Array(EC_CODEWORDS).fill(0));

  for (let i = 0; i < dataCodewords.length; i += 1) {
    const factor = buffer[i];
    if (factor === 0) {
      continue;
    }
    for (let j = 0; j < generator.length; j += 1) {
      buffer[i + j] ^= galoisMultiply(generator[j], factor);
    }
  }

  return buffer.slice(buffer.length - EC_CODEWORDS);
}

function appendBits(target, value, bitLength) {
  for (let i = bitLength - 1; i >= 0; i -= 1) {
    target.push((value >>> i) & 1);
  }
}

function toDataCodewords(content) {
  const bytes = Array.from(new TextEncoder().encode(content));
  if (bytes.length > 106) {
    throw new Error("当前访问地址过长，无法生成本地二维码，请使用签到链接。");
  }

  const bits = [];
  appendBits(bits, 0b0100, 4);
  appendBits(bits, bytes.length, 8);
  bytes.forEach((byte) => appendBits(bits, byte, 8));

  const capacity = DATA_CODEWORDS * 8;
  const remaining = capacity - bits.length;
  appendBits(bits, 0, Math.min(4, Math.max(remaining, 0)));

  while (bits.length % 8 !== 0) {
    bits.push(0);
  }

  const codewords = [];
  for (let i = 0; i < bits.length; i += 8) {
    let value = 0;
    for (let j = 0; j < 8; j += 1) {
      value = (value << 1) | bits[i + j];
    }
    codewords.push(value);
  }

  const padBytes = [0xec, 0x11];
  let padIndex = 0;
  while (codewords.length < DATA_CODEWORDS) {
    codewords.push(padBytes[padIndex % 2]);
    padIndex += 1;
  }

  return codewords;
}

function buildMatrix() {
  return Array.from({ length: QR_SIZE }, () => Array(QR_SIZE).fill(null));
}

function buildFunctionMap() {
  return Array.from({ length: QR_SIZE }, () => Array(QR_SIZE).fill(false));
}

function setModule(modules, functions, row, col, value) {
  if (row < 0 || row >= QR_SIZE || col < 0 || col >= QR_SIZE) {
    return;
  }
  modules[row][col] = Boolean(value);
  functions[row][col] = true;
}

function placeFinder(modules, functions, top, left) {
  for (let r = -1; r <= 7; r += 1) {
    for (let c = -1; c <= 7; c += 1) {
      const row = top + r;
      const col = left + c;
      const isDark = (
        r >= 0
        && r <= 6
        && c >= 0
        && c <= 6
        && (
          r === 0
          || r === 6
          || c === 0
          || c === 6
          || (r >= 2 && r <= 4 && c >= 2 && c <= 4)
        )
      );
      setModule(modules, functions, row, col, isDark);
    }
  }
}

function placeAlignment(modules, functions, centerRow, centerCol) {
  for (let r = -2; r <= 2; r += 1) {
    for (let c = -2; c <= 2; c += 1) {
      const isDark = Math.max(Math.abs(r), Math.abs(c)) !== 1;
      setModule(modules, functions, centerRow + r, centerCol + c, isDark);
    }
  }
}

function placeTiming(modules, functions) {
  for (let i = 8; i < QR_SIZE - 8; i += 1) {
    if (!functions[6][i]) {
      setModule(modules, functions, 6, i, i % 2 === 0);
    }
    if (!functions[i][6]) {
      setModule(modules, functions, i, 6, i % 2 === 0);
    }
  }
}

function reserveFormatInfo(modules, functions) {
  for (let i = 0; i < 15; i += 1) {
    if (i < 6) {
      setModule(modules, functions, i, 8, false);
    } else if (i < 8) {
      setModule(modules, functions, i + 1, 8, false);
    } else {
      setModule(modules, functions, QR_SIZE - 15 + i, 8, false);
    }

    if (i < 8) {
      setModule(modules, functions, 8, QR_SIZE - i - 1, false);
    } else if (i < 9) {
      setModule(modules, functions, 8, 15 - i, false);
    } else {
      setModule(modules, functions, 8, 14 - i, false);
    }
  }

  setModule(modules, functions, QR_SIZE - 8, 8, true);
}

function getBchDigit(value) {
  let digit = 0;
  let current = value;
  while (current !== 0) {
    digit += 1;
    current >>>= 1;
  }
  return digit;
}

function getFormatBits(maskPattern) {
  const data = (1 << 3) | maskPattern;
  let bits = data << 10;
  while (getBchDigit(bits) - getBchDigit(FORMAT_POLY) >= 0) {
    bits ^= FORMAT_POLY << (getBchDigit(bits) - getBchDigit(FORMAT_POLY));
  }
  return ((data << 10) | bits) ^ FORMAT_MASK;
}

function placeFormatInfo(modules, functions, maskPattern) {
  const bits = getFormatBits(maskPattern);
  for (let i = 0; i < 15; i += 1) {
    const isDark = ((bits >>> i) & 1) === 1;
    if (i < 6) {
      setModule(modules, functions, i, 8, isDark);
    } else if (i < 8) {
      setModule(modules, functions, i + 1, 8, isDark);
    } else {
      setModule(modules, functions, QR_SIZE - 15 + i, 8, isDark);
    }

    if (i < 8) {
      setModule(modules, functions, 8, QR_SIZE - i - 1, isDark);
    } else if (i < 9) {
      setModule(modules, functions, 8, 15 - i, isDark);
    } else {
      setModule(modules, functions, 8, 14 - i, isDark);
    }
  }

  setModule(modules, functions, QR_SIZE - 8, 8, true);
}

function applyMask(maskPattern, row, col) {
  if (maskPattern === 0) {
    return (row + col) % 2 === 0;
  }
  return false;
}

function placeData(modules, functions, codewords) {
  const bits = [];
  codewords.forEach((codeword) => appendBits(bits, codeword, 8));

  let bitIndex = 0;
  let row = QR_SIZE - 1;
  let direction = -1;

  for (let col = QR_SIZE - 1; col > 0; col -= 2) {
    if (col === 6) {
      col -= 1;
    }

    while (true) {
      for (let offset = 0; offset < 2; offset += 1) {
        const currentCol = col - offset;
        if (functions[row][currentCol]) {
          continue;
        }

        let isDark = false;
        if (bitIndex < bits.length) {
          isDark = bits[bitIndex] === 1;
        }
        if (applyMask(MASK_PATTERN, row, currentCol)) {
          isDark = !isDark;
        }

        modules[row][currentCol] = isDark;
        bitIndex += 1;
      }

      row += direction;
      if (row < 0 || row >= QR_SIZE) {
        row -= direction;
        direction = -direction;
        break;
      }
    }
  }
}

function matrixToSvgDataUrl(modules, options = {}) {
  const scale = Number(options.scale || 6);
  const foreground = options.foreground || "#111827";
  const background = options.background || "#ffffff";
  const size = QR_SIZE + QUIET_ZONE * 2;

  const rects = [];
  for (let row = 0; row < QR_SIZE; row += 1) {
    for (let col = 0; col < QR_SIZE; col += 1) {
      if (!modules[row][col]) {
        continue;
      }
      rects.push(`<rect x="${col + QUIET_ZONE}" y="${row + QUIET_ZONE}" width="1" height="1" />`);
    }
  }

  const svg = [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" width="${size * scale}" height="${size * scale}" shape-rendering="crispEdges">`,
    `<rect width="${size}" height="${size}" fill="${background}" />`,
    `<g fill="${foreground}">`,
    rects.join(""),
    "</g>",
    "</svg>",
  ].join("");

  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

export function createQrCodeDataUrl(content, options = {}) {
  const dataCodewords = toDataCodewords(content);
  const ecCodewords = createErrorCorrection(dataCodewords);
  const modules = buildMatrix();
  const functions = buildFunctionMap();

  placeFinder(modules, functions, 0, 0);
  placeFinder(modules, functions, 0, QR_SIZE - 7);
  placeFinder(modules, functions, QR_SIZE - 7, 0);
  placeAlignment(modules, functions, 30, 30);
  placeTiming(modules, functions);
  reserveFormatInfo(modules, functions);
  placeData(modules, functions, dataCodewords.concat(ecCodewords));
  placeFormatInfo(modules, functions, MASK_PATTERN);

  return matrixToSvgDataUrl(modules, options);
}
