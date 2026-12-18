#!/usr/bin/env node

import { fileURLToPath } from 'url';
import { dirname, join } from 'path';
import { readdir, readFile, writeFile, stat, access } from 'fs/promises';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const distDir = join(__dirname, '..', 'dist');

async function fixImports(filePath) {
  try {
    const content = await readFile(filePath, 'utf-8');
    
    // Fix relative imports by adding .js extension
    let fixedContent = content
      .replace(/from ['"](\.\S*?)['"];/g, (match, path) => {
        if (path.endsWith('.js') || path.endsWith('.json') || path.includes('node_modules')) {
          return match;
        }
        return match.replace(path, path + '.js');
      })
      .replace(/import\((['"])(\.\S*?)\1\)/g, (match, quote, path) => {
        if (path.endsWith('.js') || path.endsWith('.json') || path.includes('node_modules')) {
          return match;
        }
        return match.replace(path, path + '.js');
      });

    // Fix specific directory imports that should use index.js
    fixedContent = fixedContent
      .replace(/from ['"](\.\S*?)\/services\.js['"];/g, 'from "$1/services/index.js";')
      .replace(/from ['"](\.\S*?)\/dspy\.js['"];/g, 'from "$1/dspy/index.js";')
      .replace(/from ['"](\.\S*?)\/mcp\.js['"];/g, 'from "$1/mcp/index.js";')
      .replace(/from ['"](\.\S*?)\/types\.js['"];/g, 'from "$1/types/index.js";')
      .replace(/from ['"]\.\/services\.js['"];/g, 'from "./services/index.js";')
      .replace(/from ['"]\.\/dspy\.js['"];/g, 'from "./dspy/index.js";')  
      .replace(/from ['"]\.\/mcp\.js['"];/g, 'from "./mcp/index.js";')
      .replace(/from ['"]\.\/types\.js['"];/g, 'from "./types/index.js";')
      .replace(/from ['"]\.\.\/services\.js['"];/g, 'from "../services/index.js";')
      .replace(/from ['"]\.\.\/dspy\.js['"];/g, 'from "../dspy/index.js";')
      .replace(/from ['"]\.\.\/mcp\.js['"];/g, 'from "../mcp/index.js";')
      .replace(/from ['"]\.\.\/types\.js['"];/g, 'from "../types/index.js";');

    if (content !== fixedContent) {
      await writeFile(filePath, fixedContent);
      console.log(`Fixed imports in: ${filePath}`);
    }
  } catch (error) {
    console.error(`Error fixing imports in ${filePath}:`, error.message);
  }
}

async function walkDirectory(dir) {
  try {
    const entries = await readdir(dir);
    
    for (const entry of entries) {
      const fullPath = join(dir, entry);
      const stats = await stat(fullPath);
      
      if (stats.isDirectory()) {
        await walkDirectory(fullPath);
      } else if (entry.endsWith('.js')) {
        await fixImports(fullPath);
      }
    }
  } catch (error) {
    console.error(`Error walking directory ${dir}:`, error.message);
  }
}

console.log('Fixing ES module imports...');
await walkDirectory(distDir);
console.log('Import fixing complete!');