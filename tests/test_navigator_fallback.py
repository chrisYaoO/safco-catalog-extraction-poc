from src.agents.navigator import NavigatorAgent
from src.config import TargetCategory
from src.models import FetchedPage


class FakeHttpClient:
    def __init__(self) -> None:
        self.fetched_urls: list[str] = []
        self.pages = {
            "https://www.safcodental.com/catalog/test?page=2": (
                "<a href='/product/b'>B</a><a href='/product/c'>C</a>"
            ),
            "https://www.safcodental.com/catalog/test?page=3": "<a href='/product/c'>C</a>",
        }

    def fetch(self, url: str) -> FetchedPage:
        self.fetched_urls.append(url)
        return FetchedPage(url=url, final_url=url, status_code=200, html=self.pages[url])


def test_http_fallback_paginates_deduplicates_and_preserves_order():
    http_client = FakeHttpClient()
    navigator = NavigatorAgent(http_client)
    category = TargetCategory("Test Category", "https://www.safcodental.com/catalog/test")
    first_page = FetchedPage(
        url=category.url,
        final_url=category.url,
        status_code=200,
        html="<a href='/product/a'>A</a>",
    )

    result = navigator.discover_product_links(
        category=category,
        page=first_page,
        limit=10,
        fallback_max_pages=5,
    )

    assert [link.url for link in result.product_links] == [
        "https://www.safcodental.com/product/a",
        "https://www.safcodental.com/product/b",
        "https://www.safcodental.com/product/c",
    ]
    assert {link.source for link in result.product_links} == {"category_http_fallback"}
    assert http_client.fetched_urls == [
        "https://www.safcodental.com/catalog/test?page=2",
        "https://www.safcodental.com/catalog/test?page=3",
    ]


def test_static_http_discovery_mode_skips_algolia_even_when_config_is_present():
    http_client = FakeHttpClient()
    navigator = NavigatorAgent(http_client)
    category = TargetCategory("Test Category", "https://www.safcodental.com/catalog/test")
    first_page = FetchedPage(
        url=category.url,
        final_url=category.url,
        status_code=200,
        html=(
            '<script>window.algoliaConfig = {"applicationId":"app","apiKey":"key","indexName":"idx"};</script>'
            "<a href='/product/a'>A</a>"
        ),
    )

    result = navigator.discover_product_links(
        category=category,
        page=first_page,
        limit=2,
        fallback_max_pages=1,
        discovery_mode="static-http",
    )

    assert [link.url for link in result.product_links] == ["https://www.safcodental.com/product/a"]
    assert {link.source for link in result.product_links} == {"category_http_fallback"}
