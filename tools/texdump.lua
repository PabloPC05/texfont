-- Write every glyph and rule in a box with its position, in 1/1000 em at 10pt.
local out = io.open("dump.txt", "w")
local U = 655.36
local HL, VL = node.id("hlist"), node.id("vlist")
local GL, RU, KE, GU, MA, DI = node.id("glyph"), node.id("rule"), node.id("kern"), node.id("glue"), node.id("math"), node.id("disc")
local names = {}

local function emit(...) out:write(string.format(...)) end

local function hwalk(box, x, y) end
local function vwalk(box, x, y) end

local function item(n, x, y)
  if n.id == HL then hwalk(n, x, y) else vwalk(n, x, y) end
end

function hwalk(box, x, y)
  for n in node.traverse(box.head) do
    if n.id == GL then
      local f = font.getfont(n.font) or {}
      emit("G %s|%d|%.1f|%.1f|%.2f|%.1f|%.1f|%.1f\n", f.name or "?", n.char, x / U, y / U, (f.size or 0) / 655360, n.width / U, n.height / U, n.depth / U)
      x = x + n.width
    elseif n.id == HL or n.id == VL then
      item(n, x, y - n.shift)
      x = x + n.width
    elseif n.id == RU then
      local h, d = n.height, n.depth
      if h == -1073741824 then h = box.height end
      if d == -1073741824 then d = box.depth end
      if n.width > 0 and h + d > 0 and n.subtype ~= 2 then emit("R %.1f|%.1f|%.1f|%.1f\n", x / U, (y - d) / U, (x + n.width) / U, (y + h) / U) end
      x = x + n.width
    elseif n.id == KE then x = x + n.kern
    elseif n.id == GU then x = x + node.effective_glue(n, box)
    elseif n.id == MA then x = x + (n.surround or 0)
    elseif n.id == DI and n.replace then
      local b = node.hpack(node.copy_list(n.replace))
      hwalk(b, x, y)
      x = x + b.width
    end
  end
end

function vwalk(box, x, y)
  y = y + box.height
  for n in node.traverse(box.head) do
    if n.id == HL or n.id == VL then
      y = y - n.height
      item(n, x + n.shift, y)
      y = y - n.depth
    elseif n.id == RU then
      local w = n.width
      if w == -1073741824 then w = box.width end
      if w > 0 and n.height + n.depth > 0 and n.subtype ~= 2 then emit("R %.1f|%.1f|%.1f|%.1f\n", x / U, (y - n.height - n.depth) / U, (x + w) / U, y / U) end
      y = y - n.height - n.depth
    elseif n.id == KE then y = y - n.kern
    elseif n.id == GU then y = y - node.effective_glue(n, box)
    end
  end
end

failed = false
luatexbase.add_to_callback("show_error_message", function() failed = true end, "note errors")

function dump(i)
  local b = tex.box[0]
  emit("F %d %s %.1f %.1f %.1f\n", i, failed and "bad" or "ok", b.width / U, b.height / U, b.depth / U)
  if not failed then hwalk(b, 0, 0) end
  failed = false
end
