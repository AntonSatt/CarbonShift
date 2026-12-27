"""Tests for comparing places."""

import pytest

from carbonshift.core.compare import all_places, compare_places, equivalent_places
from carbonshift.core.data.instance_match import find_equivalent
from carbonshift.core.models import CloudProvider, ResourceSpec, ResourceType
from carbonshift.core.scan import scan_resources
from carbonshift.core.servers import Server, to_resource
from carbonshift.exceptions import RegionNotFoundError, UnsupportedResourceError

AWS, GCP, AZURE = CloudProvider.AWS, CloudProvider.GCP, CloudProvider.AZURE


def server(region="eu-central-1", instance_type="t3.medium", **extra) -> ResourceSpec:
    return to_resource(Server(provider=AWS, region=region, instance_type=instance_type, **extra))


def test_equivalent_is_at_least_as_large_and_cheapest():
    assert find_equivalent("aws", "t3.medium", "azure", "swedencentral") == "Standard_B2s"


def test_steady_server_is_not_replaced_by_a_burstable_one():
    assert find_equivalent("aws", "m5.large", "azure", "swedencentral") == "Standard_D2s_v5"


def test_no_equivalent_when_nothing_is_large_enough():
    assert find_equivalent("aws", "p4d.24xlarge", "azure", "swedencentral") is None


def test_best_place_comes_first():
    result = compare_places([server()], all_places([AWS]))
    carbon = [p.total_carbon_kg_per_month for p in result.places]
    assert carbon == sorted(carbon)
    assert result.places[0].region == "eu-north-1"
    assert result.places[0].saved_carbon_kg > 0


def test_countries_limit_the_places():
    assert {region for _, region in all_places(countries=["se"])} == {
        "eu-north-1",
        "europe-north2",
        "swedencentral",
    }


def test_database_in_another_cloud_has_no_invented_price():
    database = ResourceSpec(
        name="db",
        resource_type=ResourceType.DATABASE,
        provider=AWS,
        region="eu-central-1",
        instance_type="db.r5.large",
        vcpus=2,
        memory_gb=16,
        storage_gb=100,
    )
    result = compare_places([database], equivalent_places(AWS, "eu-central-1"))
    assert result.current.cost_usd_per_month is not None
    for place in result.places:
        assert place.cost_usd_per_month is None
        assert place.no_price_for == ["db"]
        assert place.saved_cost_usd is None


def test_node_group_keeps_its_number_of_nodes():
    nodes = ResourceSpec(
        name="nodes",
        resource_type=ResourceType.COMPUTE,
        provider=AWS,
        region="eu-central-1",
        terraform_type="aws_eks_node_group",
        instance_type="m5.large",
        vcpus=6,
        memory_gb=24,
    )
    three = compare_places([server(instance_type="m5.large", count=3)], [(AZURE, "swedencentral")])
    group = compare_places([nodes], [(AZURE, "swedencentral")])
    assert group.places[0].cost_usd_per_month == three.places[0].cost_usd_per_month


def test_today_is_where_the_resources_really_are():
    mixed = [server("eu-central-1"), server("eu-north-1")]
    result = compare_places(mixed, [(AWS, "eu-west-3")])
    total = scan_resources(mixed).total_carbon_kg_per_month
    assert result.current.total_carbon_kg_per_month == pytest.approx(total)


def test_count_scales_carbon_energy_and_cost():
    one, ten = scan_resources([server()]), scan_resources([server(count=10)])
    assert ten.total_carbon_kg_per_month == pytest.approx(
        10 * one.total_carbon_kg_per_month, rel=0.01
    )
    assert ten.total_estimated_cost_usd == pytest.approx(
        10 * one.total_estimated_cost_usd, rel=0.01
    )


def test_unknown_values_get_a_suggestion():
    with pytest.raises(RegionNotFoundError, match="eu-north-1"):
        server(region="eu-nort-1")
    with pytest.raises(UnsupportedResourceError, match=r"m5\.large"):
        server(instance_type="m5.larg")


def test_european_clouds_answer_to_european_law_everywhere():
    result = compare_places([server()], all_places())
    owners = {p.provider: p.owner_country for p in result.places}
    assert owners == {
        AWS: "US",
        GCP: "US",
        AZURE: "US",
        CloudProvider.SCALEWAY: "FR",
        CloudProvider.OVHCLOUD: "FR",
    }


def test_shared_servers_are_known_from_the_price_list():
    assert find_equivalent("aws", "m5.large", "ovhcloud", "GRA") == "b3-8"
    assert find_equivalent("aws", "t3.medium", "ovhcloud", "GRA") == "d2-4"


def test_can_start_from_a_european_cloud():
    start = to_resource(Server(provider="ovhcloud", region="DE", instance_type="b3-8"))
    result = compare_places([start], all_places([AWS]))
    assert result.current.cost_usd_per_month > 0
    assert result.places[0].region == "eu-north-1"
