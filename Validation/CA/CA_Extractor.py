# SPDX-FileCopyrightText: 2023 fortiss GmbH
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileContributor: Dalal Ali, fortiss

## This file gets input from CODECO CRDs and generates a data.csv file to be used as input in PDLC-CA.


from kubernetes import client, config

## CODECO initial set of cross-layer metrics, to be obtained from NetMA, ACM, MDM.
## Check D9 and D11 for explanation on these metrics


""" K8s Config """
#config.load_incluster_config()
config.load_kube_config()

crd_client = client.CustomObjectsApi()

""" CRD Definition """
group = 'codeco.com'
version = 'v1'
namespace = 'default'
acm_plural = 'acm-mons'
mdm_plural = 'mdm-mons'
netma_plural = 'netma-mons'


def get_metrics():
    nodes = {}

    # Extract list of cluster nodes that are ready:
    cluster_api = client.CoreV1Api()
    allnodes = cluster_api.list_node().items
    ready_nodes = []
    for node in allnodes:
         for condition in node.status.conditions:
            if condition.type == "Ready" and condition.status == "True":
               ready_nodes.append(node.metadata.name)
               break

    print(ready_nodes)        
    # Fetch the CRD instance
    acm_instances = crd_client.list_namespaced_custom_object(
        group=group,
        version=version,
        namespace=namespace,
        plural=acm_plural
    )
    mdm_instances = crd_client.list_namespaced_custom_object(
        group=group,
        version=version,
        namespace=namespace,
        plural=mdm_plural
    )
    netma_instances = crd_client.list_namespaced_custom_object(
        group=group,
        version=version,
        namespace=namespace,
        plural=netma_plural
    )

    # Extract ACM data
    for acm_obj in acm_instances["items"]:
        if (acm_obj["spec"]["node_name"]) not in ready_nodes:
              continue  #skip nodes that are unresponsive (not ready)
        else: 

              nodes[acm_obj["spec"]["node_name"]] = {}
              for spec in acm_obj["spec"]:
                  if spec == "node_name":
                      continue
                  nodes[acm_obj["spec"]["node_name"]][spec] = acm_obj["spec"][spec]
      
    # Extract MDM data
    for mdm_obj in mdm_instances["items"]:
          if (mdm_obj["spec"]["node_name"]) not in ready_nodes:
              continue  #skip nodes that are unresponsive (not ready)
          else: 
               for spec in mdm_obj["spec"]:
                   if spec == "node_name":
                       continue
                   nodes[mdm_obj["spec"]["node_name"]][spec] = mdm_obj["spec"][spec]
       
    # Extract NetMA data
    for netma_obj in netma_instances["items"]:
          if (netma_obj["spec"]["node_name"]) not in ready_nodes:
              continue  #skip nodes that are unresponsive (not ready)
          else: 
              for spec in netma_obj["spec"]:
                  if spec == "node_name":
                      continue
                  nodes[netma_obj["spec"]["node_name"]
                        ][spec] = netma_obj["spec"][spec]
  
    return nodes     


#example= get_metrics()
#print(example)
