import socket
import ssl
from diskcache import Cache
import gzip
import tkinter
import tkinter.font
import argparse

WINDOW_HEIGHT = 720
SCROLL_STEP = 50
WINDOW_WIDTH = 1280
HSTEP, VSTEP = 13, 18
LINESPACE_MULT = 1.2
PARAGRAPH_MULT = 1.25
HALF_LEADING_MULT = 1.25
FONTS = {}
EMOJI_SIZE = 24

PRINT_DEPTH = 6


def get_font(size, weight, style):
    key = size, weight, style
    if key not in FONTS:
        font = tkinter.font.Font(size=size, slant=style, weight=weight)
        label = tkinter.Label(font=font)
        FONTS[key] = (font, label)
        return font
    return FONTS[key][0]


def print_tree(node, indent=0, depth=0):
    if depth > PRINT_DEPTH:
        return
    if isinstance(node, Element):
        print(" " * indent, node)
    for child in node.children:
        print_tree(child, indent + 2, depth + 1)


class Text:
    def __init__(self, text: str, parent):
        self.text = text
        self.parent = parent
        self.children = []

    # def __str__(self) -> str:
    #     return "Text " + self.text

    def __repr__(self):
        return repr(self.text)


class Element:
    def __init__(self, tag, attributes, parent):
        self.tag = tag
        self.parent = parent
        self.children = []
        self.attributes = attributes

    # def __str__(self) -> str:
    #     return "Tag " + self.tag

    def __repr__(self):
        return "<" + self.tag + ">"


class Emoji:
    def __init__(self, emoji: str, parent):
        self.emoji = emoji
        self.parent = parent
        self.children = []

    def __str__(self) -> str:
        return "Emoji " + self.emoji


class HTMLParser:
    SELF_CLOSING_TAGS = ["area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"]  # fmt: skip
    HEAD_TAGS = ["base", "basefont", "bgsound", "noscript", "link", "meta", "title", "style", "script"]  # fmt: skip

    def __init__(self, body: str):
        self.body = body
        self.unfinished = []
        self.script = False

    def implicit_tags(self, tag):
        while True:
            open_tags = [node.tag for node in self.unfinished]
            if open_tags == [] and tag != "html":
                self.add_tag("html")
            elif open_tags == ["html"] and tag not in ["head", "body", "/html"]:
                if tag in self.HEAD_TAGS:
                    self.add_tag("head")
                else:
                    self.add_tag("body")
            elif open_tags == ["html", "head"] and tag not in ["/head"] + self.HEAD_TAGS:
                self.add_tag("/head")
            else:
                break

    def add_text(self, text: str):
        if not self.unfinished or text.isspace() or text == "":
            return
        self.implicit_tags(None)
        parent = self.unfinished[-1]
        node = Text(text, parent)
        parent.children.append(node)

    def add_emoji(self, emoji: str):
        parent = self.unfinished[-1]
        node = Emoji(emoji, parent)
        parent.children.append(node)

    def get_attributes(self, text: str):
        tag, others = text.split(" ", 1) if " " in text else [text, ""]
        tag = tag.casefold()
        attributes = {}
        while len(others):
            others = others.strip()
            if others == "/":
                others = ""
                continue
            head, tail = others.split("=", 1) if "=" in others else [others, ""]
            while " " in head:
                first, rest = head.split(" ", 1)
                attributes[first.casefold()] = ""
                head = rest
            if head:
                if not tail.startswith('"') and not tail.startswith("'"):
                    others = ""
                else:
                    value, others = tail[1:].split(tail[0], 1)
                    attributes[head.casefold()] = value

        return tag, attributes

    def add_tag(self, tag: str):
        tag, attributes = self.get_attributes(tag)
        if tag.startswith("!"):
            return
        self.implicit_tags(tag)
        if tag.startswith("/"):
            if len(self.unfinished) == 1:
                return
            if tag == "/script":
                self.script = False
            if not self.unfinished[-1].tag == tag[1:]:
                self.add_tag(tag[1:])
            node = self.unfinished.pop()
            parent = self.unfinished[-1]
            parent.children.append(node)
        elif tag in self.SELF_CLOSING_TAGS:
            parent = self.unfinished[-1]
            node = Element(tag, attributes, parent)
            parent.children.append(node)
        else:
            if tag == "script":
                self.script = True
            if tag == "p" and self.unfinished[-1].tag == ["p"] or tag == "li" and self.unfinished[-1].tag == "li":
                node = self.unfinished.pop()
                parent = self.unfinished[-1]
                parent.children.append(node)
            parent = self.unfinished[-1] if self.unfinished else None
            node = Element(tag.casefold(), attributes, parent)
            self.unfinished.append(node)

    def finish(self):
        if not self.unfinished:
            self.implicit_tags(None)
        while len(self.unfinished) > 1:
            node = self.unfinished.pop()
            parent = self.unfinished[-1]
            parent.children.append(node)
        return self.unfinished.pop()

    def parse(self):
        buffer = ""
        in_tag = False
        in_entity = False
        in_comment = False
        prob_script_tag = False
        last_emoji = 0
        emoji_acc = []
        entity_acc = ""
        script_acc = ""
        for c in self.body:
            if c == "<":
                if self.script:
                    prob_script_tag = True
                    script_acc = "<"
                else:
                    in_tag = True
                    if buffer:
                        # out.append(Text(buffer))
                        self.add_text(buffer)
                        buffer = ""
            elif in_tag and not buffer and c == "!":
                in_comment = True
            elif c == ">":
                if prob_script_tag:
                    if script_acc == "</script":
                        self.add_text(buffer)
                        buffer = ""
                        self.add_tag("/script")
                        self.script = False
                        script_acc = ""
                    else:
                        buffer += script_acc + c
                        script_acc = ""
                    prob_script_tag = False
                elif self.script:
                    buffer += c
                else:
                    in_tag = False
                    if in_comment:
                        in_comment = False
                    else:
                        # out.append(Element(buffer))
                        self.add_tag(buffer)
                    buffer = ""
            elif in_comment:
                pass
            elif c == "&":
                in_entity = not self.script
            elif in_entity and c != ";":
                entity_acc += c
                if len(entity_acc) >= 5:
                    in_entity = False
                    buffer += "&" + entity_acc
                    # out.append(Text(buffer))
                    self.add_text(buffer)
                    entity_acc = buffer = ""
            elif in_entity and c == ";":
                in_entity = False
                buffer = "<" if entity_acc == "lt" else ">"
                # out.append(Text(buffer))
                self.add_text(buffer)
                entity_acc = buffer = ""
            else:
                cp = ord(c)
                typ = is_emoji(cp)
                if typ:
                    if buffer:
                        # out.append(Text(buffer))
                        self.add_text(buffer)
                        buffer = ""
                    match typ:
                        case 1:
                            if len(emoji_acc) and last_emoji != 2:
                                # out.append(Emoji("-".join(emoji_acc)))
                                self.add_emoji("-".join(emoji_acc))
                                emoji_acc = [format(cp, "X")]
                            else:
                                emoji_acc.append(format(cp, "X"))
                            last_emoji = 1
                        case 2:
                            last_emoji = 2
                            emoji_acc.append(format(cp, "X"))
                        case 3:
                            last_emoji = 3
                            emoji_acc.append(format(cp, "X"))
                        case 4:
                            emoji_acc.append(format(cp, "X"))
                            if last_emoji == 4:
                                if emoji_acc[0] == emoji_acc[1] == "1F1E6":
                                    self.add_emoji(emoji_acc[0])
                                    self.add_emoji(emoji_acc[0])
                                    # out.append(Emoji(emoji_acc[0]))
                                    # out.append(Emoji(emoji_acc[0]))
                                else:
                                    # out.append(Emoji("-".join(emoji_acc)))
                                    self.add_emoji("-".join(emoji_acc))
                                emoji_acc = []
                                last_emoji = 0
                            else:
                                last_emoji = 4
                else:
                    if len(emoji_acc):
                        self.add_emoji("-".join(emoji_acc))
                        # out.append(Emoji("-".join(emoji_acc)))
                        emoji_acc = []
                        last_emoji = 0
                    if prob_script_tag:
                        script_acc += c
                    else:
                        buffer += c
        if not in_tag and buffer:
            # out.append(Text(buffer))
            self.add_text(buffer)
        # print(list(map(str, out))[:500])
        return self.finish()


class Layout:
    def __init__(self, nodes, width: int) -> None:
        self.display_list = []
        self.line = []
        self.cursor_x = HSTEP
        self.cursor_y = VSTEP
        self.window_width = width
        self.weight = "normal"
        self.style = "roman"
        self.size = 12
        self.centered = False
        self.sup = False
        self.caps = False
        self.normal_size = 12
        self.update_constants()
        self.nodes = nodes
        self.recurse(nodes)
        self.flush()

    def update_constants(self):
        font = tkinter.font.Font(
            size=self.size,
            weight=self.weight,
            slant=self.style,
        )
        self.constants = {"sw": font.measure(" "), "ls": font.metrics("linespace")}

    def open_tag(self, tag: str, attrs: dict):
        if tag == "br":
            self.flush()
        elif tag.startswith("h1"):
            self.weight = "bold"
            self.size += 6
            self.flush()
            self.cursor_y += VSTEP
            if attrs.get("class", None) == "title":
                self.centered = True
        elif tag == "i":
            self.style = "italic"
        elif tag == "b":
            self.weight = "bold"
        elif tag == "sup":
            self.normal_size = self.size
            self.size = self.size // 2 + 1
            self.sup = True
        elif tag == "small":
            self.size -= 2
        elif tag == "abbr":
            self.size -= 2
            self.caps = True
            self.weight = "bold"
        elif tag == "big":
            self.size += 4

    def close_tag(self, tag):
        if tag == "p":
            self.flush()
            self.cursor_y += VSTEP
        elif tag == "h1":
            self.weight = "normal"
            self.size -= 6
            self.flush()
            self.cursor_y += VSTEP
            self.centered = False
        elif tag == "i":
            self.style = "roman"
        elif tag == "b":
            self.weight = "normal"
        elif tag == "sup":
            self.size = self.normal_size
            self.sup = False
        elif tag == "small":
            self.size += 2
        elif tag == "abbr":
            self.size += 2
            self.caps = False
            self.weight = "normal"
        elif tag == "big":
            self.size -= 4

    def recurse(self, node: Text | Emoji | Element):
        if isinstance(node, Text):
            if self.caps:
                node.text = node.text.upper()
            for word in node.text.split(" "):
                self.word(word)
        elif isinstance(node, Emoji):
            self.emoji(node.emoji)
        else:
            self.open_tag(node.tag, node.attributes)
            for child in node.children:
                self.recurse(child)
            self.close_tag(node.tag)

    def flush(self):
        if not self.line:
            return
        if self.centered:
            max_x = self.line[-1][0]
            start_x = (self.window_width - HSTEP - 5) // 2 - max_x // 2
            self.line = [(element[0] + start_x, *element[1:]) for element in self.line]
        metrics = [element[-1].metrics() if element[-1] else {"ascent": 0, "descent": 0} for element in self.line]
        ascents = [metric["ascent"] for metric in metrics]
        max_ascent = max(ascents)
        mean_ascent = sum(ascents) / len(metrics)
        max_descent = max([metric["descent"] for metric in metrics])
        baseline = self.cursor_y + 1.25 * max_ascent
        for x, word, em, sup, font in self.line:
            if em:
                y = baseline - EMOJI_SIZE + 2
            elif sup:
                y = baseline - mean_ascent
            else:
                y = baseline - font.metrics("ascent")
            self.display_list.append((x, y, word, em, font))
        self.cursor_y = baseline + max_descent * 1.25
        self.cursor_x = HSTEP
        self.line = []

    def word(self, word):
        font = get_font(self.size, self.weight, self.style)

        w = font.measure(word)
        hyphened = False
        if self.cursor_x + w > self.window_width - HSTEP - 5:
            if "\N{SOFT HYPHEN}" in word:
                self.hyphened_word(word, font)
                hyphened = True
            else:
                self.flush()
        if not hyphened:
            self.line.append((self.cursor_x, word, False, self.sup, font))
            self.cursor_x += w + self.constants["sw"]
        else:
            hyphened = False

    def hyphened_word(self, word, font):
        splits = word.split("\N{SOFT HYPHEN}")
        w = font.measure(splits[0])
        if self.cursor_x + w < self.window_width - HSTEP - 5:
            self.line.append((self.cursor_x, splits[0], False, self.sup, font))
            self.cursor_x += w
        else:
            self.flush()
            self.line.append((self.cursor_x, splits[0], False, self.sup, font))
            self.cursor_x += w

        for i, s in enumerate(splits[1:]):
            w = font.measure(s)
            if self.cursor_x + w < self.window_width - HSTEP - 5:
                self.line[-1] = (self.line[-1][0], self.line[-1][1] + s, *self.line[-1][2:])
                self.cursor_x += w
            elif len(self.line) == 0:
                self.line.append((self.cursor_x, s + "-", False, self.sup, font))
                self.flush()
            else:
                self.line[-1] = (self.line[-1][0], self.line[-1][1] + "-", *self.line[-1][2:])
                self.flush()
                self.line.append((self.cursor_x, s, False, self.sup, font))
                self.cursor_x += w
        if len(self.line) >= 1:
            self.cursor_x += self.constants["sw"]

    def emoji(self, emoji):
        self.line.append((self.cursor_x, emoji, True, self.sup, None))
        self.cursor_x += EMOJI_SIZE
        if self.cursor_x > self.window_width - HSTEP - 5:
            self.flush()


class Browser:
    def __init__(self, is_rtl):
        self.is_rtl = is_rtl
        self.window_height = WINDOW_HEIGHT
        self.window_width = WINDOW_WIDTH
        self.window = tkinter.Tk()
        self.canvas = tkinter.Canvas(self.window, height=WINDOW_HEIGHT, width=WINDOW_WIDTH)
        self.scroll = 0
        self.content_height = 0
        self.image_cache = {}
        self.font = tkinter.font.Font(size=16)
        self.window.bind("<Down>", self.scrolldown)
        self.window.bind("<Up>", self.scrollup)
        self.window.bind("<MouseWheel>", self.mouse_wheel)
        self.window.bind("<Button-4>", self.mouse_wheel)
        self.window.bind("<Button-5>", self.mouse_wheel)
        self.window.bind("<Configure>", self.resize)
        self.canvas.pack()

    def load(self, url):
        body = url.request()
        self.nodes = HTMLParser(body).parse()
        self.load_display()
        self.draw()

    def load_display(self):
        self.display_list = Layout(self.nodes, self.window_width).display_list
        self.content_height = 0 if len(self.display_list) == 0 else self.display_list[-1][1]

    def draw_scrollbar(self):
        scrollbar_size = int((self.window_height / self.content_height) * self.window_height)
        if scrollbar_size < 10:
            scrollbar_size = 10
        scrollbar_y = int((self.scroll / self.content_height) * self.window_height)
        self.canvas.create_rectangle(self.window_width - HSTEP, 0, self.window_width, self.window_height)
        self.canvas.create_rectangle(
            self.window_width - HSTEP + 3,
            scrollbar_y + 2,
            self.window_width - 2,
            scrollbar_y + scrollbar_size - 2,
            fill="#000000",
        )

    def draw(self):
        self.canvas.delete("all")
        if self.content_height >= self.window_height - VSTEP:
            self.draw_scrollbar()
        for x, y, w, e, f in self.display_list:
            if y < self.scroll or y > self.scroll + self.window_height:
                continue
            if e:
                img_path = f"res/openmojiog/{w}.png"
                image = self.image_cache.get(img_path, None)
                if image is None:
                    image = tkinter.PhotoImage(
                        file=img_path,
                    )
                    self.image_cache[img_path] = image

                self.canvas.create_image(x, y, image=image, anchor="nw")
            else:
                self.canvas.create_text(x, y - self.scroll, text=w, anchor="nw", font=f)

    def resize(self, e):
        if hasattr(self.window, "_after_id"):
            self.window.after_cancel(self.window._after_id)
        self.window._after_id = self.window.after(150, lambda: self.resize_final(e))

    def resize_final(self, e):
        if e.height != self.window_height and e.width != self.window_width:
            self.window_height = e.height
            self.window_width = e.width
            self.canvas.pack(fill=tkinter.BOTH, expand=1)
            self.load_display()
            self.draw()

    def scrolldown(self, e):
        self.scroll += SCROLL_STEP if (self.scroll + self.window_height) < self.content_height else 0
        self.draw()

    def scrollup(self, e):
        self.scroll -= SCROLL_STEP
        self.scroll = 0 if self.scroll < 0 else self.scroll
        self.draw()

    def mouse_wheel(self, e):
        if e.num == 4 or e.delta < 0:
            self.scrollup(e)
        elif e.num == 5 or e.delta > 0:
            self.scrolldown(e)


def is_emoji(cp: int):
    """
    ### Returns if the character value is an emoji\n
    0 - not emoji\n
    1 - normal emoji\n
    2 - ZWJ (zero-width joiner)\n
    3 - skin tone/variation modifiers and tags\n
    4 - regional indicator symbols
    """
    if cp < 0x200D:
        return 0

    if cp == 0x200D:
        return 2

    if (
        0x1F600 <= cp <= 0x1F64F
        or 0x1F300 <= cp <= 0x1F5FF
        or 0x1F680 <= cp <= 0x1F6FF
        or 0x1F900 <= cp <= 0x1F9FF
        or 0x2600 <= cp <= 0x26FF
        or 0x2700 <= cp <= 0x27BF
    ):
        return 1

    if 0x1F1E6 <= cp <= 0x1F1FF:
        return 4

    if cp == 0xFE0F or cp == 0x20E3 or 0x1F3FB <= cp <= 0x1F3FF or 0xE0020 <= cp <= 0xE007F:
        return 3

    return 0


class URL:
    def __init__(self, url):
        self.sockets = {}
        self.redirects = 0
        self.cache = Cache("./")
        if url == "":
            url = "file://./index.html"

        try:
            if url.startswith("data"):
                self.scheme, url = url.split(":", 1)
                if "," not in url:
                    self.about_blank()
                    return
                self.media_type, url = url.split(",", 1)
                self.is_base64 = self.media_type.endswith(";base64")
                self.media_type = self.media_type.removesuffix(";base64")
            elif url.startswith("view-source"):
                self.scheme, url = url.split(":", 1)
                self.subscheme, url = url.split("://", 1)
                self.port = 80 if self.subscheme == "http" else 443
            else:
                self.scheme, url = url.split("://", 1)

            if self.scheme not in ["http", "https", "file", "data", "view-source"]:
                self.about_blank()
                return

            self.parse_url(url)
        except Exception:
            self.about_blank()
            return

    def about_blank(self):
        self.scheme = "about"
        self.host = "blank"

    def parse_url(self, url):
        if self.scheme == "http":
            self.port = 80
        elif self.scheme == "https":
            self.port = 443

        if self.scheme == "file" or self.scheme == "data":
            self.path = url
        elif self.scheme in ["http", "https", "view-source"]:
            if "/" not in url:
                url = url + "/"
            self.host, url = url.split("/", 1)
            if ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)
            self.path = "/" + url

    def request(self):
        view_source = False
        try:
            if self.scheme == "about" and self.host == "blank":
                return ""
            elif self.scheme == "file":
                with open(self.path) as file:
                    return file.read()
            elif self.scheme == "data":
                if self.is_base64:
                    import base64

                    return base64.b64decode(self.path).decode("utf-8")
                return self.path
            elif self.scheme == "view-source":
                self.scheme = self.subscheme
                view_source = True
            if self.scheme == "" or self.host == "" or self.path == "":
                return ""
            url = f"{self.scheme}://{self.host}{self.path}"
            cached = self.cache.get(url, None)
            content = ""
            if cached is not None:
                status = cached["status"]
                # print(f"cached {status}")
                match status:
                    case [200, 404]:
                        content = cached["content"]
                    case 301:
                        response_headers = cached["headers"]
                    case _:
                        content = cached["content"]

            else:
                s = None
                sid = f"{self.host}:{self.port}"
                if self.sockets.get(sid, None) is not None:
                    s = self.sockets[sid]
                else:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
                    s.connect((self.host, self.port))
                    if self.scheme == "https":
                        ctx = ssl.create_default_context()
                        s = ctx.wrap_socket(s, server_hostname=self.host)
                    self.sockets[sid] = s

                request = f"GET {self.path} HTTP/1.1\r\n"
                request += f"Host: {self.host}\r\n"
                request += "Connection: keep-alive\r\n"
                request += "Accept-Encoding: gzip\r\n"
                request += "User-Agent: Browsy-1.0\r\n"
                request += "\r\n"

                s.send(request.encode("utf8"))
                response = s.makefile("rb")
                statusline = response.readline().decode("iso-8859-1")
                # print(statusline)
                version, status, explanation = statusline.split(" ", 2)
                status = int(status)
                response_headers = {}
                while True:
                    line = response.readline()
                    if line in [b"\r\n", b"\n", b""]:
                        break
                    header, value = line.decode("iso-8859-1").strip().split(":", 1)
                    response_headers[header.casefold()] = value.strip()

                cache_directives = response_headers.get("cache-control", "").split(",")
                no_store = False
                max_age = -1
                for cd in cache_directives:
                    if cd.strip().startswith("max-age"):
                        max_age = int(cd.split("=")[1])
                    else:
                        # cd.strip() == "no-store":
                        no_store = True
                # print(str(response_headers.items()), end="\n\n")

                content = b""
                if "transfer-encoding" in response_headers:
                    assert response_headers["transfer-encoding"] == "chunked"
                    while True:
                        size_line = response.readline().strip()
                        size = int(size_line, 16)
                        if size == 0:
                            response.readline()
                            break
                        content += response.read(size)
                        response.readline()

                    content_length = len(content)
                else:
                    content_length = int(response_headers.get("content-length", "0"))
                    content = response.read(content_length)

                if content_length == 0 and status != 200:
                    content = explanation
                else:
                    encoding = response_headers.get("content-encoding", None)
                    if encoding == "gzip":
                        content = gzip.decompress(content).decode("utf-8")
                    else:
                        content = content.decode("utf-8", errors="replace")

                if status in [200, 301, 404] and not no_store:
                    obj = {
                        "status": status,
                        "headers": response_headers,
                        "content": content,
                    }
                    self.cache.add(
                        url,
                        obj,
                        expire=max_age if max_age > 0 else None,
                    )

            if status > 300 and status < 400:
                if self.redirects > 6:
                    return "Too many redirects"
                self.redirects += 1
                assert "location" in response_headers
                url = response_headers.get("location", "")
                assert url != ""
                if url.startswith("/"):
                    url = self.host + url
                else:
                    self.scheme, url = url.split("://", 1)
                self.parse_url(url)
                return self.request()
            if view_source:
                return content.replace("<", "&lt;").replace(">", "&gt;")
            else:
                return content
        except Exception:
            return ""


def parse_args():
    parser = argparse.ArgumentParser(
        description="Browsy browser.",
        epilog='Example: python browser.py "https://www.example.org"',
    )

    parser.add_argument("url", help="URL to visit", default="file://./index.html", nargs="?")

    parser.add_argument("-r", "--rtl", help="RTL text rendering", action="store_true")

    args = parser.parse_args()
    return args.url, args.rtl


if __name__ == "__main__":
    url, is_rtl = parse_args()
    Browser(is_rtl).load(URL(url))
    tkinter.mainloop()
    # body = URL(url).request()
    # nodes = HTMLParser(body).parse()
    # print_tree(nodes, 0, 0)
