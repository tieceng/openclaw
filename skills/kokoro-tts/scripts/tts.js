const fs = require('fs');
const path = require('path');
const https = require('https');
const http = require('http');

const KOKORO_API_URL = process.env.KOKORO_API_URL || 'http://localhost:8880/v1/audio/speech';

const args = process.argv.slice(2);
if (args.length < 1) {
  console.error('Usage: node tts.js "<text>" [voice] [speed]');
  process.exit(1);
}

const text = args[0];
const voice = args[1] || 'af_heart';
const speed = parseFloat(args[2] || '1.0');

const outputPath = path.join(__dirname, '../media', `tts_${Date.now()}.mp3`);

const requestBody = JSON.stringify({
  model: 'kokoro',
  input: text,
  voice: voice,
  speed: speed,
  response_format: 'mp3'
});

const url = new URL(KOKORO_API_URL);
const client = url.protocol === 'https:' ? https : http;

const req = client.request(url, {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(requestBody)
  }
}, (res) => {
  if (res.statusCode !== 200) {
    console.error(`API request failed with status ${res.statusCode}`);
    res.resume();
    return;
  }

  const writeStream = fs.createWriteStream(outputPath);
  res.pipe(writeStream);

  writeStream.on('finish', () => {
    console.log(`MEDIA: ${outputPath}`);
  });

  writeStream.on('error', (err) => {
    console.error('Failed to write output file:', err);
    process.exit(1);
  });
});

req.on('error', (err) => {
  console.error('Request error:', err);
  process.exit(1);
});

req.write(requestBody);
req.end();
