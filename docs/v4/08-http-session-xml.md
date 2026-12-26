# HTTP 会话、环境认证与 XML/SOAP

在自动化编排的接口库新建或编辑接口。已有接口默认不启用自动会话或受管认证。以下配置用于获准的测试环境。

## Cookie 会话

在「认证与会话」开启自动 Cookie。登录和后续查询选相同的会话组，例如 `buyer`，把登录节点连到查询节点，再执行整条用例。同一行要模拟多个身份时，给不同身份分配不同组名。

每次调试、每次运行和每一行分别创建会话。同一行按来源（协议、主机、端口）、认证别名和组名隔离，遵循 Cookie 路径等限制。同组请求串行访问，先后依赖仍需在画布连线。跨节点共享时不要手填 Cookie 或覆盖 Host。浏览器登录态不会导入平台。Cookie 传递规则可查 [RFC 6265](https://www.rfc-editor.org/rfc/rfc6265)。

## OAuth2 与双向 TLS

平台管理员在后端进程配置环境变量 `QA_HTTP_PROFILES`，值为 JSON。外层键为项目 ID 和环境 ID，中间用英文冒号分隔。以下是示意配置，域名、文件位置与 ID 需替换。后端先安装更新后的 `backend/requirements.txt`。证书、私钥和密钥环境变量需在实际执行进程中可用，容器部署可只读挂载 PEM 文件。

```json
{
  "12:34": {
    "billing": {
      "origin": "https://billing.example.invalid",
      "token_url": "https://identity.example.invalid/oauth/token",
      "client_id": "qa-runner",
      "client_secret_env": "QA_BILLING_CLIENT_SECRET",
      "scope": "report.read",
      "ca_file": "/run/secrets/test-ca.pem",
      "cert_file": "/run/secrets/client-chain.pem",
      "key_file": "/run/secrets/client-key.pem",
      "key_password_env": "QA_BILLING_KEY_PASSWORD"
    }
  }
}
```

- **只用 OAuth2** 时省略证书链、私钥和私钥口令配置。客户端密钥放在 `client_secret_env` 指向的独立环境变量中。在接口选择别名后移除手填 Authorization。
- **只用 mTLS** 时省略令牌地址、客户端 ID、客户端密钥引用与 scope。私钥无口令时省略 `key_password_env`。省略 `ca_file` 使用系统信任根。组合模式下令牌服务和目标服务共用 TLS 上下文，须确认两处均获授权接收该客户端证书。参考 [Python TLS 上下文](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.load_cert_chain)。
- 重启后，项目有证据权限的写入用户在「认证与会话 → 环境认证」选择别名。只返回别名与能力标志。切换环境会按新环境重新解析别名。目标是整个 HTTPS 来源，路径不构成权限隔离。请使用专门的低权限测试身份，禁止将生产凭据、私钥或客户文件提交到仓库。
- 支持 [OAuth2 客户端凭据模式](https://www.rfc-editor.org/rfc/rfc6749#section-4.4)，令牌端点使用 HTTPS、HTTP Basic 和表单参数，禁止重定向。Bearer 令牌在单行内按会话缓存，按 expires_in 提前重新获取。缺少有效期时下次重新请求。401 清除缓存，写请求不自动重发。暂不支持浏览器授权码、PKCE、交互式登录或直接上传 P12 文件。

## XML 和 SOAP

请求体选 Raw，响应处理选 XML 或 SOAP。XML 默认请求类型为 application/xml，SOAP 默认 text/xml。SOAP 1.2 可手动设置 application/soap+xml 及业务要求的 action。平台发送用户提供的完整报文，不自动生成 WSDL 客户端。

例如响应为 `<root xmlns:m="urn:test"><m:Value id="003">成功</m:Value></root>`，命名空间填 `m=urn:test`，多个前缀逐行填写。XPath 断言填 `./m:Value`，期望值填「成功」。提取器选 XPath，路径填 `.//m:Value/@id`，提取结果为字符串 `003`。默认命名空间也需分配前缀。

支持根节点 `.`、子路径、后代路径和末尾普通属性，返回首个匹配值。暂不支持谓词、函数与完整 XPath 语法。拒绝 DTD 和外部实体，限制 2 MiB、64 层和 20000 个元素。请使用受支持并及时更新的 Python 与 Expat，参考 [Python XML 处理注意事项](https://docs.python.org/3/library/xml.html)。

SOAP 模式检查 1.1 或 1.2 的 Envelope 和唯一 Body，内置 soap、soap12 两个前缀。默认遇到 Fault 即失败，包括 HTTP 200。勾选「必须返回 Fault」后要求实际出现 Fault，预期 HTTP 500 还须显式设置状态码断言。

## 验证范围

本机回环服务、临时证书和合成数据验证握手、凭据交换、令牌失效、Cookie 分组和数据行隔离、XML 取值、SOAP Fault 与结构限制。Chrome 验证配置保存和回读。尚未联调企业身份服务、真实网关、私有 CA 轮换、代理和生产并发场景。字段遮盖不能识别任意格式的敏感内容，请仅使用脱敏数据。
