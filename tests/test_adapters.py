"""语言适配器合同测试：每种语言都必须在同样三个场景里抽到候选，保证换语言不换口径。
新增语言时，在 FIXTURES 里加一份同样三个场景的样例，测试会自动覆盖。"""
import os, re, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import check  # noqa: E402

# 每种语言同样三个场景：带编号的接口（5-04）、列表接口（7-12）、方法里有事务（7-07）
FIXTURES = {
    "Java/Kotlin": (".java", """@RestController
@RequestMapping("/api/orders")
public class OrderController {
    @GetMapping("/{id}")
    public Order getById(@PathVariable long id) { return svc.get(id); }
    @GetMapping("/list")
    public Page<Order> list(int page, int size) { return svc.list(page, size); }
}
@Service
class PayService {
    @Transactional
    public void settle(long id) { client.post("/pay"); }
}
""", "getById", "list", "settle"),
    "C#": (".cs", """[ApiController]
[Route("api/orders")]
public class OrdersController : ControllerBase
{
    [HttpGet("{id}")]
    public IActionResult GetById(long id) { return Ok(id); }
    [HttpGet("list")]
    public IActionResult List(int page) { return Ok(page); }
    public async Task Settle(long id)
    {
        using var tx = await _db.Database.BeginTransactionAsync();
        await tx.CommitAsync();
    }
}
""", "GetById", "List", "Settle"),
    "Python": (".py", """from fastapi import APIRouter
router = APIRouter()

@router.get("/orders/{order_id}")
async def get_order(order_id: int):
    return await svc.get(order_id)

@router.get("/orders/list")
async def list_orders(page: int = 1):
    return await svc.list(page)

def settle(order_id):
    with transaction.atomic():
        client.post("/pay")
""", "get_order", "list_orders", "settle"),
    "Go": (".go", """package api
func Register(r *gin.Engine) {
    r.GET("/orders/:id", getOrder)
    r.GET("/orders/list", listOrders)
}
func (s *Service) Settle(ctx context.Context, id int64) error {
    tx, err := s.db.BeginTx(ctx, nil)
    if err != nil { return err }
    return tx.Commit()
}
""", "/orders/:id", "/orders/list", "Settle"),
    "TypeScript/JavaScript": (".ts", """@Controller('orders')
export class OrdersController {
  @Get(':id')
  async findOne(@Param('id') id: string) { return this.svc.get(id); }
  @Get('list')
  async list(@Query('page') page: number) { return this.svc.list(page); }
}
export async function settle(id: string) {
  await prisma.$transaction(async (tx) => { await tx.order.update({ where: { id } }); });
}
""", "findOne", "list", "settle"),
}

def found(lang, kind, ext, body, want=None):
    out = []
    for ad in check.ADAPTERS:
        if ad[0] != lang or ad[2] != kind or not ext.endswith(ad[1]) and ext not in ad[1]: continue
        for (a, e, name, ctx) in check.spans(body, ad):
            if want and not (re.search(want, name, re.I) or re.search(want, ctx, re.I)): continue
            out.append(name)
    return out

class Contract(unittest.TestCase):
    def test_every_language_meets_the_same_contract(self):
        for lang, (ext, body, idn, listn, txn) in FIXTURES.items():
            with self.subTest(lang=lang):
                self.assertIn(idn, found(lang, "endpoint", ext, body, check.IDY), "5-04 带编号的接口")
                self.assertIn(listn, found(lang, "endpoint", ext, body, check.LISTY), "7-12 列表接口")
                self.assertIn(txn, found(lang, "tx", ext, body), "7-07 事务方法")
                self.assertNotIn(listn, found(lang, "endpoint", ext, body, check.IDY) if lang != "Go" else [], "列表接口不应算作带编号的接口")

    def test_every_sampling_language_has_a_fixture(self):
        self.assertEqual({ad[0] for ad in check.ADAPTERS}, set(FIXTURES))

if __name__ == "__main__":
    unittest.main()
