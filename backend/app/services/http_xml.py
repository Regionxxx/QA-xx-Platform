"""Bounded XML and SOAP parsing with a read-only ElementTree path subset."""
import re
from xml.etree import ElementTree as ET
from xml.parsers import expat


SOAP = {"soap": "http://schemas.xmlsoap.org/soap/envelope/",
        "soap12": "http://www.w3.org/2003/05/soap-envelope"}
NAME = r"[A-Za-z_][\w.-]*"
STEP = rf"(?:{NAME}:)?{NAME}"


def namespaces(opts):
    mapping = dict(SOAP)
    for line in str(opts.get("namespaces") or "").splitlines():
        if not line.strip():
            continue
        alias, _, uri = line.partition("=")
        alias = alias.strip()
        if not re.fullmatch(NAME, alias) or alias in mapping or not uri.strip():
            raise ValueError("命名空间须逐行填写前缀=URI，前缀唯一，soap 与 soap12 已预置")
        mapping[alias] = uri.strip()
    return mapping


def parse_xml(content):
    parser = expat.ParserCreate(namespace_separator="}")
    builder = ET.TreeBuilder()
    depth = count = 0

    def qualified(name):
        return "{" + name if "}" in name else name

    def start(name, attrs):
        nonlocal depth, count
        depth += 1
        count += 1
        if depth > 64 or count > 20000 or len(attrs) > 128:
            raise ValueError("XML 超过结构限制")
        builder.start(qualified(name), {qualified(k):v for k,v in attrs.items()})

    def end(name):
        nonlocal depth
        depth -= 1
        builder.end(qualified(name))

    def reject(*args):
        raise ValueError("XML 不允许 DTD 或外部实体")

    parser.StartDoctypeDeclHandler = parser.ExternalEntityRefHandler = reject
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = builder.data
    try:
        parser.Parse(content, True)
        return builder.close()
    except (expat.ExpatError, ET.ParseError, LookupError, UnicodeError):
        raise ValueError("XML 结构或编码无效") from None


def xml_error(response, opts):
    try:
        root = parse_xml(response.pop("_xml_bytes", response.get("text", "")))
        ns = namespaces(opts)
    except ValueError as exc:
        return str(exc)
    response["_xml"] = root, ns
    meta = response.setdefault("transfer", {})
    meta.update(protocol=opts["mode"], root=root.tag.split("}")[-1][:100])
    if opts["mode"] == "soap":
        for version, uri in SOAP.items():
            prefix = "{" + uri + "}"
            if root.tag == prefix + "Envelope":
                bodies = root.findall(prefix + "Body")
                if len(bodies) != 1:
                    return "SOAP 必须包含唯一 Body"
                fault = bodies[0].find(prefix + "Fault") is not None
                meta.update(envelope=version, fault=fault)
                if fault != bool(opts.get("expect_fault")):
                    return "收到未预期的 SOAP Fault" if fault else "缺少预期的 SOAP Fault"
                return None
        return "响应缺少 SOAP 1.1 或 1.2 Envelope"
    return None


def lookup(response, expr):
    if "_xml" not in response:
        raise ValueError("XPath 需要选择 XML 或 SOAP 响应处理方式")
    root, ns = response["_xml"]
    path, _, attribute = expr.partition("/@")
    if len(expr) > 512 or not re.fullmatch(rf"\.(?://?{STEP}(?:/{STEP})*)?", path):
        raise ValueError("XPath 仅支持 .、./子路径、.//后代路径及末尾 /@属性")
    if "/@" in expr and not re.fullmatch(NAME, attribute):
        raise ValueError("XML 属性名称无效")
    try:
        node = root if path == "." else root.find(path, ns)
    except (SyntaxError, KeyError):
        raise ValueError("XPath 命名空间前缀未定义") from None
    if node is None:
        return False, None
    if attribute:
        return attribute in node.attrib, node.get(attribute)
    return True, "".join(node.itertext()).strip()
